/*
    This file is part of darktable,
    Copyright (C) 2026 darktable developers.

    darktable is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.
*/

#pragma once

#include "common/image.h"

/**
 * Prototype vertical slice for TALBOT AI Engine Task Contract v1.1 (F1 only).
 * Sends an imported image via BinaryRef (scheme=file) over local IPC
 * (Windows Named Pipe / Unix Domain Socket HTTP/1.1 + JSON), runs:
 *   GET /v1/capabilities -> GET /v1/models -> POST /v1/jobs/estimate
 *   -> POST /v1/jobs -> poll GET /v1/jobs/{id} -> GET /v1/jobs/{id}/result
 * and ingests the returned float32 mask into a darktable raster mask table.
 *
 * @return 0 on success, non-zero on error.
 */
int dt_ai_engine_slice_run_f1(const dt_imgid_t imgid,
                              const char *endpoint,
                              const char *model_id,
                              const char *class_name);
