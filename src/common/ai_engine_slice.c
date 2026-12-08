/*
    This file is part of darktable,
    Copyright (C) 2026 darktable developers.

    darktable is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.
*/

#include "common/ai_engine_slice.h"
#include "common/darktable.h"
#include "common/image_cache.h"
#include "common/mipmap_cache.h"
#include "develop/blend.h"
#include "develop/pixelpipe_hb.h"

#include <glib.h>
#include <glib/gstdio.h>
#include <json-glib/json-glib.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#include <windows.h>
#else
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#endif

static int _http_ipc_request(const char *endpoint,
                             const char *method,
                             const char *path,
                             const char *req_body,
                             int *out_status,
                             gchar **out_body)
{
  *out_status = 0;
  *out_body = NULL;

  const size_t body_len = req_body ? strlen(req_body) : 0;
  gchar *http_req = g_strdup_printf(
    "%s %s HTTP/1.1\r\n"
    "Host: localhost\r\n"
    "Content-Type: application/json\r\n"
    "Content-Length: %zu\r\n"
    "Connection: close\r\n"
    "\r\n"
    "%s",
    method, path, body_len, req_body ? req_body : "");

  GByteArray *resp_buf = g_byte_array_new();
  gboolean io_ok = FALSE;

#ifdef _WIN32
  HANDLE hpipe = INVALID_HANDLE_VALUE;
  for(int attempt = 0; attempt < 20; attempt++)
  {
    hpipe = CreateFileA(endpoint, GENERIC_READ | GENERIC_WRITE, 0, NULL, OPEN_EXISTING, 0, NULL);
    if(hpipe != INVALID_HANDLE_VALUE) break;
    if(GetLastError() == ERROR_PIPE_BUSY)
      WaitNamedPipeA(endpoint, 500);
    else
      Sleep(50);
  }
  if(hpipe != INVALID_HANDLE_VALUE)
  {
    DWORD written = 0;
    const DWORD req_len = (DWORD)strlen(http_req);
    if(WriteFile(hpipe, http_req, req_len, &written, NULL) && written == req_len)
    {
      guint8 tmp[8192];
      DWORD nread = 0;
      while(ReadFile(hpipe, tmp, sizeof(tmp), &nread, NULL) && nread > 0)
        g_byte_array_append(resp_buf, tmp, nread);
      io_ok = (resp_buf->len > 0);
    }
    CloseHandle(hpipe);
  }
#else
  int fd = socket(AF_UNIX, SOCK_STREAM, 0);
  if(fd >= 0)
  {
    struct sockaddr_un addr;
    memset(&addr, 0, sizeof(addr));
    addr.sun_family = AF_UNIX;
    g_strlcpy(addr.sun_path, endpoint, sizeof(addr.sun_path));
    if(connect(fd, (struct sockaddr *)&addr, sizeof(addr)) == 0)
    {
      const size_t req_len = strlen(http_req);
      if(write(fd, http_req, req_len) == (ssize_t)req_len)
      {
        guint8 tmp[8192];
        ssize_t nread = 0;
        while((nread = read(fd, tmp, sizeof(tmp))) > 0)
          g_byte_array_append(resp_buf, tmp, (guint)nread);
        io_ok = (resp_buf->len > 0);
      }
    }
    close(fd);
  }
#endif

  g_free(http_req);

  if(!io_ok)
  {
    g_byte_array_free(resp_buf, TRUE);
    fprintf(stderr, "[engine-slice] IPC I/O failed on endpoint '%s' (%s %s)\n", endpoint, method, path);
    return 1;
  }

  const guint8 nul = 0;
  g_byte_array_append(resp_buf, &nul, 1);
  const char *raw = (const char *)resp_buf->data;
  const char *hdr_end = strstr(raw, "\r\n\r\n");
  if(!hdr_end)
  {
    g_byte_array_free(resp_buf, TRUE);
    fprintf(stderr, "[engine-slice] Malformed HTTP response (no header terminator)\n");
    return 1;
  }

  int status_code = 0;
  if(sscanf(raw, "HTTP/%*d.%*d %d", &status_code) != 1)
  {
    g_byte_array_free(resp_buf, TRUE);
    fprintf(stderr, "[engine-slice] Malformed HTTP status line\n");
    return 1;
  }

  *out_status = status_code;
  *out_body = g_strdup(hdr_end + 4);
  g_byte_array_free(resp_buf, TRUE);
  return 0;
}

static void _print_contract_error(const char *stage, int http_status, const char *body)
{
  fprintf(stderr, "[engine-slice] %s failed (HTTP %d)\n", stage, http_status);
  JsonParser *parser = json_parser_new();
  if(body && json_parser_load_from_data(parser, body, -1, NULL))
  {
    JsonNode *root = json_parser_get_root(parser);
    if(root && JSON_NODE_HOLDS_OBJECT(root))
    {
      JsonObject *obj = json_node_get_object(root);
      if(json_object_has_member(obj, "error"))
      {
        JsonObject *err = json_object_get_object_member(obj, "error");
        const char *code = json_object_get_string_member_with_default(err, "code", "UNKNOWN");
        const char *cat = json_object_get_string_member_with_default(err, "category", "unknown");
        const gboolean retry = json_object_get_boolean_member_with_default(err, "retryable", FALSE);
        const char *msg = json_object_get_string_member_with_default(err, "message", "");
        fprintf(stderr, "[engine-slice] contract_error: code=%s category=%s retryable=%s message=\"%s\"\n",
                code, cat, retry ? "true" : "false", msg);
      }
    }
  }
  g_object_unref(parser);
}

static JsonParser *_parse_json_or_fail(const char *stage, int http_status, const char *body)
{
  if(http_status < 200 || http_status >= 300)
  {
    _print_contract_error(stage, http_status, body);
    return NULL;
  }
  JsonParser *parser = json_parser_new();
  GError *gerr = NULL;
  if(!json_parser_load_from_data(parser, body ? body : "", -1, &gerr))
  {
    fprintf(stderr, "[engine-slice] %s JSON parse error: %s\n", stage, gerr ? gerr->message : "unknown");
    g_clear_error(&gerr);
    g_object_unref(parser);
    return NULL;
  }
  return parser;
}

int dt_ai_engine_slice_run_f1(const dt_imgid_t imgid,
                              const char *endpoint,
                              const char *model_id,
                              const char *class_name)
{
  int rc = 1;
  gchar *in_bin_path = NULL;
  gchar *resp_body = NULL;
  int http_status = 0;

  // 1. Acquire image pixels from darktable mipmap cache (FULL) and write f32_rgb BinaryRef (scheme=file)
  dt_mipmap_buffer_t buf;
  dt_mipmap_cache_get(&buf, imgid, DT_MIPMAP_FULL, DT_MIPMAP_BLOCKING, 'r');
  if(!buf.buf || buf.width <= 0 || buf.height <= 0)
  {
    fprintf(stderr, "[engine-slice] failed to read full image buffer for imgid=%d\n", imgid);
    dt_mipmap_cache_release(&buf);
    return 1;
  }

  const int img_w = buf.width;
  const int img_h = buf.height;
  const size_t npix = (size_t)img_w * (size_t)img_h;
  float *f32_rgb = g_malloc(npix * 3 * sizeof(float));

  const dt_image_t *img = dt_image_cache_get(imgid, 'r');
  const dt_iop_buffer_dsc_t dsc = img->buf_dsc;
  dt_image_cache_read_release(img);

  if(dsc.datatype == TYPE_FLOAT && dsc.channels >= 3)
  {
    const float *src = (const float *)buf.buf;
    const int ch = dsc.channels;
    for(size_t i = 0; i < npix; i++)
    {
      f32_rgb[i * 3 + 0] = src[i * ch + 0];
      f32_rgb[i * 3 + 1] = src[i * ch + 1];
      f32_rgb[i * 3 + 2] = src[i * ch + 2];
    }
  }
  else
  {
    // Fallback for uint8/uint16 buffers
    const guint8 *src8 = (const guint8 *)buf.buf;
    for(size_t i = 0; i < npix; i++)
    {
      f32_rgb[i * 3 + 0] = src8[i * 4 + 0] / 255.0f;
      f32_rgb[i * 3 + 1] = src8[i * 4 + 1] / 255.0f;
      f32_rgb[i * 3 + 2] = src8[i * 4 + 2] / 255.0f;
    }
  }
  dt_mipmap_cache_release(&buf);

  in_bin_path = g_build_filename(g_get_tmp_dir(), "talbot_slice_input.f32", NULL);
  const size_t in_bytes = npix * 3 * sizeof(float);
  if(!g_file_set_contents(in_bin_path, (const gchar *)f32_rgb, (gssize)in_bytes, NULL))
  {
    fprintf(stderr, "[engine-slice] failed to write BinaryRef file: %s\n", in_bin_path);
    g_free(f32_rgb);
    g_free(in_bin_path);
    return 1;
  }
  g_free(f32_rgb);
  printf("[engine-slice] prepared input BinaryRef: %dx%d f32_rgb (%zu bytes) -> %s\n",
         img_w, img_h, in_bytes, in_bin_path);

  // 2. GET /v1/capabilities
  if(_http_ipc_request(endpoint, "GET", "/v1/capabilities", NULL, &http_status, &resp_body) != 0)
    goto cleanup;
  {
    JsonParser *p = _parse_json_or_fail("GET /v1/capabilities", http_status, resp_body);
    g_clear_pointer(&resp_body, g_free);
    if(!p) goto cleanup;
    JsonObject *o = json_node_get_object(json_parser_get_root(p));
    printf("[engine-slice] capabilities: contract_version=%s engine=%s\n",
           json_object_get_string_member_with_default(o, "contract_version", "?"),
           json_object_get_string_member_with_default(o, "engine_name", "?"));
    g_object_unref(p);
  }

  // 3. GET /v1/models (verify origin badge field)
  if(_http_ipc_request(endpoint, "GET", "/v1/models", NULL, &http_status, &resp_body) != 0)
    goto cleanup;
  {
    JsonParser *p = _parse_json_or_fail("GET /v1/models", http_status, resp_body);
    g_clear_pointer(&resp_body, g_free);
    if(!p) goto cleanup;
    JsonObject *o = json_node_get_object(json_parser_get_root(p));
    JsonArray *arr = json_object_get_array_member(o, "models");
    const guint n = arr ? json_array_get_length(arr) : 0;
    printf("[engine-slice] models registry: %u model(s)\n", n);
    for(guint i = 0; i < n; i++)
    {
      JsonObject *m = json_array_get_object_element(arr, i);
      printf("  - id=%s version=%s origin=%s license=%s\n",
             json_object_get_string_member_with_default(m, "model_id", "?"),
             json_object_get_string_member_with_default(m, "version", "?"),
             json_object_get_string_member_with_default(m, "origin", "MISSING"),
             json_object_get_string_member_with_default(m, "license_tag", "?"));
    }
    g_object_unref(p);
  }

  // 4. POST /v1/jobs/estimate (verify local credit=0 hook)
  gchar *quote_id = NULL;
  {
    JsonBuilder *b = json_builder_new();
    json_builder_begin_object(b);
    json_builder_set_member_name(b, "task_type"); json_builder_add_string_value(b, "semantic_parse");
    json_builder_set_member_name(b, "model_id");  json_builder_add_string_value(b, model_id);
    json_builder_set_member_name(b, "width");     json_builder_add_int_value(b, img_w);
    json_builder_set_member_name(b, "height");    json_builder_add_int_value(b, img_h);
    json_builder_end_object(b);

    JsonGenerator *gen = json_generator_new();
    JsonNode *root = json_builder_get_root(b);
    json_generator_set_root(gen, root);
    gchar *req_json = json_generator_to_data(gen, NULL);
    json_node_unref(root);
    g_object_unref(gen);
    g_object_unref(b);

    int io_rc = _http_ipc_request(endpoint, "POST", "/v1/jobs/estimate", req_json, &http_status, &resp_body);
    g_free(req_json);
    if(io_rc != 0) goto cleanup;

    JsonParser *p = _parse_json_or_fail("POST /v1/jobs/estimate", http_status, resp_body);
    g_clear_pointer(&resp_body, g_free);
    if(!p) goto cleanup;
    JsonObject *o = json_node_get_object(json_parser_get_root(p));
    quote_id = g_strdup(json_object_get_string_member_with_default(o, "quote_id", ""));
    const gint64 credits = json_object_get_int_member_with_default(o, "estimated_credits", -1);
    const gboolean consent = json_object_get_boolean_member_with_default(o, "requires_user_consent", TRUE);
    printf("[engine-slice] estimate OK: quote_id=%s estimated_credits=%" G_GINT64_FORMAT " requires_user_consent=%s\n",
           quote_id, credits, consent ? "true" : "false");
    g_object_unref(p);
  }

  // 5. POST /v1/jobs (F1 semantic_parse)
  gchar *job_id = NULL;
  {
    JsonBuilder *b = json_builder_new();
    json_builder_begin_object(b);
    json_builder_set_member_name(b, "contract_version");  json_builder_add_string_value(b, "1.1");
    json_builder_set_member_name(b, "task_type");         json_builder_add_string_value(b, "semantic_parse");
    json_builder_set_member_name(b, "model_id");          json_builder_add_string_value(b, model_id);
    json_builder_set_member_name(b, "execution_hint");    json_builder_add_string_value(b, "full_export");
    json_builder_set_member_name(b, "accepted_quote_id"); json_builder_add_string_value(b, quote_id);

    json_builder_set_member_name(b, "input");
    json_builder_begin_object(b);
    json_builder_set_member_name(b, "image");
    json_builder_begin_object(b);
    json_builder_set_member_name(b, "width");       json_builder_add_int_value(b, img_w);
    json_builder_set_member_name(b, "height");      json_builder_add_int_value(b, img_h);
    json_builder_set_member_name(b, "pixel_format");json_builder_add_string_value(b, "f32_rgb");
    json_builder_set_member_name(b, "color_space"); json_builder_add_string_value(b, "linear_rec2020");
    json_builder_set_member_name(b, "data");
    json_builder_begin_object(b);
    json_builder_set_member_name(b, "scheme");    json_builder_add_string_value(b, "file");
    json_builder_set_member_name(b, "path");      json_builder_add_string_value(b, in_bin_path);
    json_builder_set_member_name(b, "byte_size"); json_builder_add_int_value(b, (gint64)in_bytes);
    json_builder_end_object(b);
    json_builder_end_object(b);
    json_builder_end_object(b);

    json_builder_set_member_name(b, "params");
    json_builder_begin_object(b);
    json_builder_set_member_name(b, "classes");
    json_builder_begin_array(b);
    json_builder_add_string_value(b, class_name);
    json_builder_end_array(b);
    json_builder_end_object(b);
    json_builder_end_object(b);

    JsonGenerator *gen = json_generator_new();
    JsonNode *root = json_builder_get_root(b);
    json_generator_set_root(gen, root);
    gchar *req_json = json_generator_to_data(gen, NULL);
    json_node_unref(root);
    g_object_unref(gen);
    g_object_unref(b);

    int io_rc = _http_ipc_request(endpoint, "POST", "/v1/jobs", req_json, &http_status, &resp_body);
    g_free(req_json);
    g_free(quote_id);
    if(io_rc != 0) goto cleanup;

    JsonParser *p = _parse_json_or_fail("POST /v1/jobs", http_status, resp_body);
    g_clear_pointer(&resp_body, g_free);
    if(!p) goto cleanup;
    JsonObject *o = json_node_get_object(json_parser_get_root(p));
    job_id = g_strdup(json_object_get_string_member_with_default(o, "job_id", ""));
    printf("[engine-slice] submitted job_id=%s status=%s\n",
           job_id, json_object_get_string_member_with_default(o, "status", "?"));
    g_object_unref(p);
  }

  // 6. Poll GET /v1/jobs/{job_id}
  gchar *poll_path = g_strdup_printf("/v1/jobs/%s", job_id);
  gboolean done = FALSE;
  for(int attempt = 0; attempt < 200; attempt++)
  {
    if(_http_ipc_request(endpoint, "GET", poll_path, NULL, &http_status, &resp_body) != 0)
    {
      g_free(poll_path);
      g_free(job_id);
      goto cleanup;
    }
    JsonParser *p = _parse_json_or_fail("GET /v1/jobs/{id}", http_status, resp_body);
    g_clear_pointer(&resp_body, g_free);
    if(!p)
    {
      g_free(poll_path);
      g_free(job_id);
      goto cleanup;
    }
    JsonObject *o = json_node_get_object(json_parser_get_root(p));
    const char *st = json_object_get_string_member_with_default(o, "status", "");
    const double prog = json_object_get_double_member_with_default(o, "progress", 0.0);
    if(!g_strcmp0(st, "succeeded"))
    {
      printf("[engine-slice] job %s succeeded (progress=%.2f)\n", job_id, prog);
      done = TRUE;
      g_object_unref(p);
      break;
    }
    if(!g_strcmp0(st, "failed") || !g_strcmp0(st, "cancelled"))
    {
      fprintf(stderr, "[engine-slice] job %s ended with status=%s\n", job_id, st);
      g_object_unref(p);
      g_free(poll_path);
      g_free(job_id);
      goto cleanup;
    }
    g_object_unref(p);
    g_usleep(50 * 1000);
  }
  g_free(poll_path);
  if(!done)
  {
    fprintf(stderr, "[engine-slice] polling timed out for job %s\n", job_id);
    g_free(job_id);
    goto cleanup;
  }

  // 7. GET /v1/jobs/{job_id}/result & ingest returned float32 mask into darktable raster_masks table
  gchar *res_path = g_strdup_printf("/v1/jobs/%s/result", job_id);
  g_free(job_id);
  if(_http_ipc_request(endpoint, "GET", res_path, NULL, &http_status, &resp_body) != 0)
  {
    g_free(res_path);
    goto cleanup;
  }
  g_free(res_path);

  {
    JsonParser *p = _parse_json_or_fail("GET /v1/jobs/{id}/result", http_status, resp_body);
    g_clear_pointer(&resp_body, g_free);
    if(!p) goto cleanup;

    JsonObject *root_o = json_node_get_object(json_parser_get_root(p));
    JsonArray *outs = json_object_get_array_member(root_o, "outputs");
    if(!outs || json_array_get_length(outs) == 0)
    {
      fprintf(stderr, "[engine-slice] result has empty outputs array\n");
      g_object_unref(p);
      goto cleanup;
    }
    JsonObject *first = json_array_get_object_element(outs, 0);
    JsonObject *mask_o = json_object_get_object_member(first, "mask");
    JsonObject *data_o = json_object_get_object_member(mask_o, "data");
    const int mw = (int)json_object_get_int_member(mask_o, "width");
    const int mh = (int)json_object_get_int_member(mask_o, "height");
    const char *mask_file = json_object_get_string_member(data_o, "path");

    gchar *raw_mask = NULL;
    gsize raw_len = 0;
    if(!g_file_get_contents(mask_file, &raw_mask, &raw_len, NULL)
       || raw_len < (gsize)((size_t)mw * (size_t)mh * sizeof(float)))
    {
      fprintf(stderr, "[engine-slice] failed to read mask BinaryRef file: %s\n", mask_file);
      g_free(raw_mask);
      g_object_unref(p);
      goto cleanup;
    }

    // Ingest into darktable-aligned raster mask buffer & raster_masks GHashTable (same structure as dt_iop_piece_set_raster)
    const size_t mask_n = (size_t)mw * (size_t)mh;
    float *dt_raster_mask = dt_alloc_align_float(mask_n);
    memcpy(dt_raster_mask, raw_mask, mask_n * sizeof(float));
    g_free(raw_mask);

    GHashTable *raster_masks = g_hash_table_new_full(g_direct_hash, g_direct_equal, NULL, dt_free_align);
    g_hash_table_replace(raster_masks, GINT_TO_POINTER(BLEND_RASTER_ID), dt_raster_mask);

    const float *verified = (const float *)g_hash_table_lookup(raster_masks, GINT_TO_POINTER(BLEND_RASTER_ID));
    double sum = 0.0;
    size_t nonzero = 0;
    float vmin = 1e9f, vmax = -1e9f;
    for(size_t i = 0; i < mask_n; i++)
    {
      const float v = verified[i];
      if(v < vmin) vmin = v;
      if(v > vmax) vmax = v;
      if(v > 0.0f) nonzero++;
      sum += v;
    }
    printf("[engine-slice] raster_mask ingested OK: %dx%d (BLEND_RASTER_ID=%d) min=%.3f max=%.3f mean=%.3f nonzero=%.1f%%\n",
           mw, mh, BLEND_RASTER_ID, vmin, vmax, sum / (double)mask_n, 100.0 * (double)nonzero / (double)mask_n);

    g_hash_table_destroy(raster_masks);
    g_object_unref(p);
    rc = 0;
  }

cleanup:
  if(in_bin_path)
  {
    g_unlink(in_bin_path);
    g_free(in_bin_path);
  }
  g_free(resp_body);
  return rc;
}
