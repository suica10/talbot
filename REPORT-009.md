# TALBOT Phase 1 ソースコード調査報告（指示書 #009）

- **対象リポジトリ**: `github.com/suica10/talbot`（darktable 5.6.2 系）
- **基準コミット**: `d152bc1` (`origin/talbot/phase1-toolkit`)
- **作業ブランチ**: `talbot/phase1-survey-009`
- **基準実測環境（Phase 1 デスクトップ機）**: Intel Core Ultra 7 265KF（20 論理 CPU = 8P + 12E、HT なし） / 64 GB RAM / NVIDIA RTX 3080（10 GB VRAM） / Windows UCRT64 / 評価画像 GFX 102MP RAF（11648×8736 / 8736×11648、101.76M 画素、RGBA32F 1 枚 = 1.628 GB、1ch float = 407 MB、uint16 RAW = 203.5 MB）
- **変更コード**: `tools/phase1/parse_perf.py` のみ（§4 のパーサ修正。darktable 本体のソース変更・ビルド・テスト実行は未実施）

---

## 1. 調査範囲と確認済みファイル一覧

燃費規律に従い、指示書 #009 §2 の対象サブシステムおよび直接依存ファイルのみをピンポイントで閲覧した。

| 対象領域 | 閲覧ファイル・行範囲 | 所見の有無 |
| :--- | :--- | :--- |
| §2.1 `filmicrgb` CPU 並列化 | `src/iop/filmicrgb.c:58-360, 887-2569, 3030-3105`<br>`src/common/bspline.h:1-226`<br>`src/common/gamut_mapping.h:1-189`<br>`src/common/colorspaces_inline_conversions.h:1050-1240`<br>`src/common/dwt.h:1-80`<br>`src/common/darktable.h:131-132` | あり（§2.1、B-01〜B-04, B-06, B-08）<br>`src/common/dwt.h:1-80` は確認済み・所見なし |
| §2.2 シリアルフェーズ・コピー | `src/imageio/imageio_rawspeed.cc:1-627`<br>`src/imageio/imageio.c:860-910, 1043-1580`<br>`src/imageio/imageio_jpeg.c:250-560`<br>`src/imageio/format/jpeg.c:1-350`<br>`src/iop/rawprepare.c:322-415`<br>`src/iop/temperature.c:532-615`<br>`src/iop/highlights.c:814-875`<br>`src/develop/pixelpipe_hb.c:197-315, 1855-2010, 2030-2975` | あり（§2.2、B-05, B-06）<br>`rawprepare.c:322-415`・`temperature.c:532-615`・`highlights.c:814-875` の並列化自体は正常（確認済み・バグ所見なし） |
| §2.3 OpenCL 固定費・`demosaic` | `src/common/opencl.c:1740-1775, 2764-3100, 3220-3475, 3580-3705, 3969-4180`<br>`src/common/opencl.h:32`<br>`src/iop/demosaic.c:470-640, 906-1230`<br>`src/iop/demosaicing/rcd.c:400-550`（参照抜粋） | あり（§2.3、B-10） |
| §2.4 OpenCL タイリング判定 | `src/develop/tiling.c:720, 974-982, 1245-1645, 1784-1792`<br>`src/iop/filmicrgb.c:2059-2081` | あり（§2.4、B-02, B-07） |
| §2.5 `colorin`/`colorout` スパイク | `src/iop/colorin.c:630-755, 900-1095, 1180-1310`<br>`src/iop/colorout.c:310-760`<br>`src/develop/pixelpipe_cache.c:31-85, 295-380` | あり（§2.5、B-09） |
| §4 ログパーサ修正 | `tools/phase1/parse_perf.py:1-167` | あり（§4 で修正・単体検証済み） |

---

## 2. サブシステム別技術調査結果

### 2.1 `filmicrgb` の CPU 並列化調査（稼働率 ~13/20 コア、7.09–7.25s、実使用メモリ ~12 GB）

Phase 1 実測で `filmicrgb` CPU は単独 7.09–7.25s、平均 ~13/20 コア稼働、実メモリ ~12 GB を消費する。ソースコードから特定された原因は以下の 4 層が重畳している。

1. **ハイブリッド CPU（8P + 12E）に対する静的 OpenMP スケジューリング**
   - `src/common/darktable.h:131-132` にて `DT_OMP_FOR` / `DT_OMP_FOR_SIMD` が `schedule(static)` にハードコードされており、`src/iop/filmicrgb.c` の全並列ループ（`1050, 1081, 1124, 1197, 1248, 1362, 1402, 1448, 1490, 1550, 1868, 1919, 1971, 2012, 2032, 2051`）および `src/common/bspline.h:152, 189` が均等分割（各スレッド `N/20`）で実行される。
   - Core Ultra 7 265KF（Lion Cove 8P + Skymont 12E、HT なし）では P コアが E コアより ~1.5–1.8× 速く担当スライスを完了し、毎 OpenMP 暗黙バリアで E コアの完了を待機してアイドル化する。さらにハイライト再構築マスクや `filmic_spline` / `gamut_mapping` 内の条件分岐の画素偏りが静的スライスの負荷不均衡を増幅する。
2. **シリアルな数 GB 確保/解放と Windows ページフォルト競合（実測 ~12 GB の正体）**
   - `filmicrgb.c:2109` で `mask`（`407 MB`）を無条件確保し、`filmicrgb.c:2133-2134` で `reconstructed`（`1.63 GB`）を `!run_fast` であれば **`recover_highlights` や `enable_highlight_reconstruction` に関わらず無条件確保**する（B-04）。
   - ハイライト再構築が走ると（`filmicrgb.c:2137-2179`）、メインスレッド上で `inpainted`（`1.63 GB`）、`reconstruct_highlights()` 内（`1292-1297`）で `LF_even`（`1.63 GB`）、`LF_odd`（`1.63 GB`）、`HF_RGB`（`1.63 GB`）を直列確保する。入出力バッファ（`in` 1.63 GB + `out` 1.63 GB）と合算すると **`~11.8 GB`** となり、Phase 1 実測の ~12 GB と一致する。
   - さらに既定値 `high_quality_reconstruction == 1`（`filmicrgb.c:191`）のとき、`reconstruct_highlights()`（`2154`）が `4.89 GB` を解放した直後に `norms`（`407 MB`）+ `ratios`（`1.63 GB`）を確保し、2 回目の `reconstruct_highlights()`（`2169`）で再び `4.89 GB` を確保・解放する。Windows UCRT64 上の大容量 `malloc`/`free` は直接 `VirtualAlloc`/`VirtualFree` に落ちるため、シリアルなカーネル VAD ロックと初回タッチ時の ~250 万ページのゼロページフォルト（PFN ロック競合）が CPU 並列効率を押し下げる。
3. **102MP 時の 40〜80 OpenMP バリア・未融合 wavelet パス・DRAM 帯域飽和**
   - `get_scales()`（`filmicrgb.c:1259-1275`）は 102MP に対して上限 `MAX_NUM_SCALES = 10`（`1034`）を返す。`reconstruct_highlights()`（`1329-1380`）は 1 スケールあたり **4 個の独立した OpenMP 領域**（`blur_2D_Bspline` → `HF = detail - LF` → `blur_2D_Bspline(mult=1)` → `wavelets_reconstruct_*`）を起動するため、1 パスで 40 バリア、HQ 2 パスで **80 バリア**・計 350 GB 超の DRAM トラフィックが発生する。
   - `src/common/bspline.h:179` にはブラーと差分抽出を融合した `decompose_2D_Bspline()` が既に存在するにもかかわらず、`filmicrgb.c:1358-1367` は未融合の `blur_2D_Bspline()` + 独立減算ループを呼び出しており、1 スケール当たり `4.89 GB`（10 スケール × 2 パスで最大 ~98 GB）の冗長な DRAM 読み書きを発生させている。また `mult = 64..512` では 5 タップ縦ストライドが最大 95 MB に達し、20 スレッド間で L2/L3 キャッシュを完全にスラッシングする。
4. **`filmic_v5` 本体の非 SIMD スカラー演算と冗長な色空間往復**
   - 既定カラーサイエンス `DT_FILMIC_COLORSCIENCE_V5` の `filmic_v5()`（`filmicrgb.c:1946-2004`）は `DT_OMP_FOR()`（非 SIMD）で、画素ごとに `RGB_tone_mapping_v4`（スカラー `log2f` × 3、`filmicrgb.c:916` に非ベクトル化コメントあり + `filmic_spline` × 3 + `dt_vector_pow1`）＋ `norm_tone_mapping_v4`（`log2f` + `filmic_spline` + スカラー `powf`）＋ `RGB_to_Ych` × 2 を実行する。
   - さらに `gamut_mapping()` 内の `gamut_check_RGB()`（`filmicrgb.c:1652-1689`）は、`min_pix >= 0.f`（`black_offset == 0`、大半の画素が該当）であっても **無条件に `Ych -> RGB -> Ych` 往復変換**を行い、`Ych_max_chroma()`（`src/common/gamut_mapping.h:172-189`）の除算 6 回を経てさらに 3 回目の `Ych -> RGB` 変換を実行している。

---

### 2.2 シリアルフェーズとモジュール間メモリコピー

`filmic OFF` パイプラインで平均 CPU 稼働率 61%（ピーク 90%）に希釈される主要因は、パイプライン前後の完全シリアルフェーズと、パイプライン中盤のキャッシュライン間ピンポンコピーにある。

1. **RAW 読み込みフェーズ（`src/imageio/imageio_rawspeed.cc`）**
   - `dt_exif_read()`（`179`）と `dt_exif_img_check_additional_tags()`（`278`）で Exiv2 によるファイルオープン・パースを直列に 2 回実行。
   - `dt_pthread_mutex_lock(&darktable.readFile_mutex); f.readFile();`（`189-191`）がグローバルミューテックス配下で ~200 MB RAF を直列読み込み。
   - `d->decodeRaw()`（`200`）は rawspeed 側で OpenMP 並列化されているが、デコード後のミップマップキャッシュ格納で **ピッチ一致時にシングルスレッドの `memcpy(buf, ..., bufSize_mipmap)`（203.5 MB、line `405`）** を実行している（対照的に `else` 側の line `409` は OpenMP 並列の `dt_imageio_flip_buffers`（`src/imageio/imageio.c:872`）を呼ぶ非対称構造）。
2. **初期軽量モジュール群（`rawprepare` / `temperature` / `highlights`）**
   - `rawprepare.c:342`（`DT_OMP_FOR_SIMD(collapse(2))`）、`temperature.c:551, 589`（`DT_OMP_FOR()`）は並列化されている。ベース入力は `scale == 1.0f` かつアライン済みならゼロコピー（`pixelpipe_hb.c:1862-1872`）。
   - 一方で各モジュールが 2 本のキャッシュライン間で 407 MB 出力バッファを毎回別領域へ書き出す（`rawprepare`: 203 MB→407 MB、`temperature`: 407 MB→407 MB、`highlights`: 407 MB→407 MB）ため、メモリ帯域・キャッシュ効率の面でインプレース化／融合の余地が大きい。
3. **エクスポート後処理・JPEG 書き出し（`src/imageio/imageio.c:1398-1530`, `src/imageio/format/jpeg.c:171-291`）**
   - **完全シリアルな bit 深度変換**: `bpp == 8`（`hq_process` 時、`imageio.c:1405-1414, 1424-1433`）と `bpp == 16`（`imageio.c:1454-1461`）は、101.76M 画素の float→uint8/uint16 in-place 変換を **シングルスレッド**で実行（`imageio.c:1405` に `// convert in place, this is unfortunately very serial..` のコメントあり）。
   - **不要な全画面バイトスワップ**: `!hq_process`・`bpp == 8`・`!display_byteorder` 時（`imageio.c:1438-1445`）、`gamma` 出力（BGRA）と `format/jpeg.c` 入力（RGBX）の差異を埋めるためだけに 407 MB の R↔B スワップパスを追加実行。
   - **シングルスレッド 2 パス JPEG エンコード＋1 行コピー**: `format/jpeg.c:213` が `cinfo.optimize_coding = 1`（全 102MP 量子化 DCT 係数を内部保持してから `jpeg_finish_compress` で 2 パス Huffman 符号化）を有効化。さらに `quality > 92` で 4:4:4（`206-207`）、`quality > 95` で `JDCT_FLOAT`（`208`）に切り替わり、`278-281` では libjpeg-turbo の `JCS_EXT_RGBX`/`JCS_EXT_BGRX` を使わず **シングルスレッドで 1 スキャンラインずつ RGBA→RGB（407 MB→305 MB）コピー**してから `jpeg_write_scanlines` に渡している。
   - **メタデータの三重ファイル書き換え**: `imageio.c:1504`（`dt_exif_read_blob` で RAF を 3 回目オープン）→ `format/jpeg.c:286-288`（JPEG を閉じた後に Exiv2 `dt_exif_write_blob` で JPEG 全体を再オープン・再書き出し。`imageio_jpeg.c:553` のように `jpeg_write_marker` でインライン書込みしていない）→ `imageio.c:1527`（`dt_exif_xmp_attach_export` で JPEG 全体をさらに再オープン・再書き出し）。

---

### 2.3 OpenCL モジュール毎 ~0.085s 固定費と `demosaic` GPU < CPU の原因

1. **`--bench-module agx`（0.012s/iter）vs 実パイプライン（~0.085s/module フロア）の構造差**
   - `_opencl_benchmark`（`src/develop/pixelpipe_hb.c:1645-1678`）は 50 回反復ループの **外側で 1 回だけ** `dt_opencl_alloc_device()` して出力バッファ `bout` を再利用する。
   - 対して実パイプライン `_dev_pixelpipe_process_rec()`（`pixelpipe_hb.c:2068-2897`）は、`[dev_pixelpipe]` 計時区間内で **全モジュール毎に以下 3 処理を毎回実行**している:
     1. **毎モジュール 1.63 GB `CL_MEM_OBJECT_IMAGE2D` 新規確保**（`pixelpipe_hb.c:2368` → `opencl.c:3409` `clCreateImage`）— GPU テクスチャのプールや 2 バッファピンポン再利用が存在しない。
     2. **Export パイプでの無条件 `clFinish()` 強制**（`pixelpipe_hb.c:2514` → `src/common/opencl.c:1754-1767` `dt_opencl_finish_sync_pipe`）:
        ```c
        if(!asyncmode || exporting)
          return dt_opencl_finish(devid);
        ```
        `DT_DEV_PIXELPIPE_EXPORT` では `opencl_async_pixelpipe` 設定に関わらず毎モジュールで `clFinish(cmd_queue)` と `dt_opencl_events_flush()`（`-d perf` 時は全イベントの `clWaitForEvents` + `clGetEventProfilingInfo`）を実行し、GPU コマンドキューを完全にドレインする。
     3. **前モジュール 1.63 GB 入力画像の即座破棄**（`pixelpipe_hb.c:2783` → `opencl.c:3312` `clReleaseMemObject`）。
   - Windows WDDM ドライバ上で 1.63 GB の 2D テクスチャに対する `clCreateImage` + `clFinish` + `clReleaseMemObject` を毎モジュール繰り返すと、カーネル側ビデオメモリ確保/解放（`D3DKMTCreateAllocation2`/`Destroy`）とキュー同期が直列化し、カーネル実行時間 10ms 未満の軽量モジュールにも ~85ms の固定フロアが乗る。
2. **`demosaic` GPU（0.27–0.49s）が CPU（0.14–0.17s）より遅い原因**
   - GFX 102MP は Bayer 配列（既定 RCD）。`src/iop/demosaicing/rcd.c:425-550` の `process_rcd_cl()` は、上記のパイプライン出力 1.63 GB 確保＋`clFinish`＋入力解放に加えて、内部で **9 個のフルフレーム GPU オブジェクトを毎回確保・破棄**する:
     - `dev_tmp`（4ch 画像 `1.63 GB`, lines `425, 465`）
     - 8 本の 1ch バッファ（`cfa`, `VH_dir`, `PQ_dir`, `VP_diff`, `HQ_diff`, `rgb0`, `rgb1`, `rgb2` 各 `407 MB` = `3.26 GB`, lines `470-477, 543-550`）
   - 合計 **`~6.9 GB`** の WDDM GPU メモリ確保/破棄と 12 回のグローバルメモリ経由カーネルパスが直列発生する（`demosaic.c:572` のメモリ係数も CPU `perpix = 2` に対し GPU `perpix = 10`）。一方 CPU 版 RCD は小タイル分割で L1/L2 キャッシュ内に中間配列を収容できるため、102MP では GPU を 2〜3 倍上回る。

---

### 2.4 OpenCL タイリング判定（`filmicrgb` `1×3`、`overlap 1024`）と `resourcelevel` 無効の原因

1. **64 GB RAM や `resourcelevel=unrestricted` が効かない理由**
   - `dt_opencl_check_tuning()`（`src/common/opencl.c:3647-3661`）は GPU 利用可能メモリ `used_available` を **VRAM 容量（`max_global_mem` = RTX 3080 10 GB）から `DT_OPENCL_DEFAULT_HEADROOM`（`600 MB`, `src/common/opencl.h:32`）を差し引いた値のみ**で決定する。`resourcelevel=unrestricted`（`fraction=1024`）にしても上限は ~9.4–9.6 GB であり、64 GB システム RAM は OpenCL タイリング判定に一切寄与しない。
2. **`filmicrgb.c:2059-2081` の 2 つの明確なバグ（B-02）**
   - **`tiling->factor_cl` のコピペ誤記（L2073）**:
     ```c
     tiling->factor    = run_fast ? 2.25f : 9.0f; // L2072 (CPU)
     tiling->factor_cl = run_fast ? 9.0f  : 9.0f; // L2073 (GPU: 両枝が 9.0f!)
     ```
     ハイライト再構築が OFF（`run_fast == TRUE`）でも GPU は `9.0 × 1.628 GB = 14.65 GB > ~9.6 GB` を要求し、`dt_opencl_image_fits_device()`（`opencl.c:3677-3700`）が **常に `FALSE`** を返して強制タイリングとなる。本来 `2.25f` であれば必要量は `3.66 GB < 9.6 GB` となり **タイリング不要**である。
   - **`tiling->overlap` の無条件設定（L2078）**:
     `tiling->overlap = max_filter_radius;`（`1 << get_scales()`、102MP では `1 << 10 = 1024`）が `run_fast == TRUE`（完全ピクセル独立処理で本来 `overlap = 0`）でも無条件設定されている。
3. **`1×3` タイル分割の正確な算出とオーバーラップ／転送ペナルティ（`src/develop/tiling.c:1344-1608`）**
   - `available ≈ 9.6 GB`、`factor = 9.0`（pinned 確保時は L1348 で `pinned_buffer_overhead = 2.0f` を加算し計 `11.0`）→ `singlebuffer = available / factor ≈ 0.87–1.07 GB` → `scale = singlebuffer / 1.628 GB ≈ 0.536–0.655 >= 0.333f`。
   - L1365–1372 により、縦長 `8736×11648`（`width < height` かつ `scale >= 0.333f`）では高さのみ縮小（`height ≈ 6240–7630`）され、有効タイル高 `tile_ht = height - 2 * 1024 ≈ 4192–5582` となる。よって `tiles_x = 1`、`tiles_y = ceil(11648 / tile_ht) = 3` の **`1×3` 分割**が成立する（横長 `11648×8736` では `3×1`）。
   - ペナルティ内訳:
     - 境界 2 箇所 × `2048` 行（上限 `4096` 行、実効画素数 **+17.6%〜+35.2% 増**）の重複転送・重複計算。
     - タイリング突入前の 1.63 GB GPU→CPU ダウンロード（`pixelpipe_hb.c:2531`）。
     - タイル毎の H2D/D2H 転送＋**コメントアウトされた `// DT_OMP_FOR` によるシングルスレッド pinned 出力コピー（`tiling.c:1591-1595`）**＋毎タイル `clFinish()`（`tiling.c:1606`）＋`filmicrgb.c:2446` の同期リードバック（`blocking=TRUE`）。
     - 次段モジュール（`colorout`）での 1.63 GB CPU→GPU 再アップロード（`pixelpipe_hb.c:2257`）。

---

### 2.5 単発スパイク（`colorin` 0.487s / `colorout` 0.615s）の構造的説明

1. **`colorout` 0.615s（`filmic ON` パイプで発生）**
   - **確定要因（GPU 経路）**: `filmicrgb` がタイリング（`1×3`）で処理されると、出力はホスト RAM に書き戻され `*cl_mem_output = NULL` となる（`pixelpipe_hb.c:2298-2302, 2588`）。次段 `colorout` は `cl_mem_input == NULL` で突入するため、**`colorout` の `[dev_pixelpipe]` 計時区間内**に以下が丸ごと計上される:
     1. 1.63 GB フルフレームのホスト→GPU 再アップロード（`pixelpipe_hb.c:2257` `dt_opencl_copy_host_to_device`）。
     2. GPU 上での `IOP_CS_RGB → IOP_CS_LAB` 色空間変換（`pixelpipe_hb.c:2265`: 1.63 GB 追加確保＋LUT アップロード＋変換カーネル＋旧 1.63 GB 解放）。
     3. `dev_out` 1.63 GB 確保（`2368`）。
     4. `colorout.c:335-345` による毎回非キャッシュの 5 オブジェクト（`dev_m`, `dev_r/g/b` 256×256 画像, `dev_coeffs`）の `CL_MEM_COPY_HOST_PTR` アップロード。
     5. `clFinish`（`2514`）＋入力 1.63 GB 解放（`2783`）。
     - `filmic OFF` や `agx`（非タイリング）では `cl_mem_input` が VRAM 上に留まるため ① が発生せず、`filmic ON` パイプ特有のスパイクとなる構造が完全に一致する。
   - **補助要因（CPU 経路・未確定）**: `src/iop/colorout.c:477` の `if(is_linear || 1)`（B-09）により 1 パス統合処理が無効化され、Pass 1（non-temporal store でキャッシュ迂回書き出し）→ Pass 2（1.63 GB を DRAM から全再読込）の 2 パス＋前段の RGB→Lab 変換が走る。
2. **`colorin` 0.487s（単発発生）**
   - **確定メカニズム（CPU 経路 — 2 本目キャッシュラインの初回ページフォルト）**: `dt_dev_pixelpipe_init_export`（`pixelpipe_hb.c:204` → `src/develop/pixelpipe_cache.c:58-66`）は Export 用に 2 本の 1.63 GB キャッシュライン（計 3.26 GB）を事前確保するが、Windows `VirtualAlloc` のデマンドページングにより初回書込み時まで物理ページが割り当てられない。
     - `rawprepare` / `temperature` / `highlights` は 1ch 出力のため先頭 407 MB しか書かない。
     - `demosaic` がキャッシュライン A の残り 1.22 GB を初めてフォルトする。
     - **`colorin` がキャッシュライン B の残り 1.22 GB（~30 万ページ）を初めて 20 スレッド同時に書き込む**ため、Windows カーネルの PFN ロック競合による初回限定スパイクが発生する。以降は A/B 両ラインが物理メモリ確定済みのため再発しない。
   - **補助仮説（GPU 経路・未確定）**: GPU 経路でも `colorin` は `demosaic` 直後で初の 4ch 入出力モジュールであり、`colorin.c:697-712` が毎回 7 個の非キャッシュ `CL_MEM_COPY_HOST_PTR` オブジェクトをアップロードするほか、`demosaic` RCD の ~6.9 GB WDDM 確保/破棄直後の VRAM 回収・ページングスパイク、または単発の H2D 転送が重なる可能性がある（詳細は §3.2 U-01）。

---

## 3. バグ所見一覧（確定 / 未確定を厳格分離）

### 3.1 確定バグ（ソースコード上で欠陥が確定したもの）

| ID | 重大度 | 箇所（`file:line`） | 欠陥内容 | 具体的な再現条件 |
| :--- | :--- | :--- | :--- | :--- |
| **B-01** | High (Crash) | `src/iop/filmicrgb.c:2109, 2115-2116` | `mask = dt_alloc_align_float(...)` の返り値を `NULL` チェックせずに `mask_clipped_pixels()` へ渡し、`mask[k/4] = weight` で NULL 参照クラッシュ（L2119・L2137 は `&& mask` をチェックしており明確なチェック漏れ）。 | 102MP 等の大画像で CPU 実行時、ハイライト再構築 ON（既定）かつメモリ圧迫下（または `dt_alloc_align_float` が `NULL` を返す低メモリ環境）で `filmicrgb` を実行する。 |
| **B-02** | High (Perf / VRAM) | `src/iop/filmicrgb.c:2073, 2078` | ① L2073 `tiling->factor_cl = run_fast ? 9.0f : 9.0f;` のコピペ誤記（CPU 側 L2072 は `run_fast ? 2.25f : 9.0f`）。② L2078 `tiling->overlap = max_filter_radius;` を `run_fast` 時にも無条件設定。 | 10 GB VRAM GPU（RTX 3080 等）で 102MP 画像を `filmicrgb` ON（ハイライト再構築 OFF または `dt_pipe_is_fast` 状態）で OpenCL エクスポートする → 本来 3.66 GB / overlap 0 で非タイリング可能なのに `1×3`（or `3×1`）・`overlap=1024` の強制タイリングが発動する。 |
| **B-03** | Medium (VRAM Leak) | `src/iop/filmicrgb.c:2406-2428, 2456-2463` | `process_cl()` 内で `input_matrix_cl` / `output_matrix_cl` / `export_input_matrix_cl` / `export_output_matrix_cl` を確保した後、`if(g->show_mask)` が `goto error;` を通らず直接 `return err;` しており、4 個の `cl_mem` バッファが毎フレームリークする。 | OpenCL 有効環境で darkroom 上の `filmicrgb` モジュールの「ハイライト再構築マスク表示（show_mask）」を ON にし、ズーム／パラメータ操作を繰り返す。 |
| **B-04** | Medium (Memory) | `src/iop/filmicrgb.c:2133-2134` | `!run_fast` のとき、`recover_highlights`（実際にクリップ画素があるか）や `enable_highlight_reconstruction` を無視して `reconstructed`（102MP で 1.63 GB）を無条件確保（直前 L2132 のコメント「we need to allocate...」と実条件が矛盾）。 | CPU 実行時、ハイライト再構築 ON かつクリップ画素ゼロの画像（または `enable_highlight_reconstruction == FALSE` だが `!dt_pipe_is_fast` の条件）で `filmicrgb` を実行すると未使用の 1.63 GB が確保・解放される。 |
| **B-05** | Medium (Resource Leak) | `src/imageio/format/jpeg.c:189-196`<br>`src/imageio/imageio_jpeg.c:514-521` | ① `g_fopen()` が `NULL` を返した際に `jpeg_destroy_compress(&cinfo)` を呼ばずに `return 1`。② `setjmp` 後に `g_fopen()` / `dt_alloc_align_uint8(row)` しているため、書込みエラーによる `longjmp` 発火時に `FILE *f` と `row` バッファがリークする。 | ① 存在しないディレクトリや書込み権限のないパスへ JPEG エクスポートする。② 書き出し中にディスク満杯（`ENOSPC`）を発生させて libjpeg エラーハンドラの `longjmp` を発火させる。 |
| **B-06** | Medium (Latent Overflow) | `src/iop/filmicrgb.c:1293, 1295, 1297`<br>`src/imageio/imageio_jpeg.c:298, 560` | ① `filmicrgb.c` で `4 * roi_out->width * roi_out->height` を 32-bit 符号付き `int` で計算（536.8M 画素超で負値オーバーフロー → 巨大 `size_t` 確保失敗／UB）。② `imageio_jpeg.c` で `cinfo.next_scanline * cinfo.image_width * 4` を 32-bit `JDIMENSION` で計算（1.07G 画素超でオーバーフロー。なお `format/jpeg.c:277` は `(size_t)` キャスト済み）。 | 537MP 超のステッチ画像等に対して `filmicrgb` ハイライト再構築 CPU 実行、または 1.07GP 超画像の `imageio_jpeg.c` 経由での読込／書出を実行する（102MP 単体では未発火）。 |
| **B-07** | Low-Medium (VRAM) | `src/develop/tiling.c:1437-1469` | OpenCL タイリングで `pinned_input` 確保（L1440-1443）が成功し `pinned_output` 確保（L1461-1468）が失敗すると `use_pinned_memory = FALSE` で unpinned 実行へフォールバックするが、`pinned_input` が即座に解放されず全タイル終了（L1613）まで VRAM を占有し続ける。 | VRAM 残量が `pinned_input` 1 枚分のみ収まる状態で OpenCL タイリング（`default_process_tiling_cl_ptp`）を実行する。 |
| **B-08** | Low-Medium (CPU/GPU Mismatch) | `src/iop/filmicrgb.c:1067 vs 2468`<br>`2165 vs 2497`<br>`2197, 2199`<br>`1048` | ① クリップ判定閾値: CPU `clipped > 9` vs GPU `is_clipped > 0`。② HQ 再構築時の色ノルム: CPU は `DT_FILMIC_METHOD_EUCLIDEAN_NORM_V1` 固定 vs GPU は `d->preserve_color` を使用。③ `filmic_split_v1` / `v2_v3` に `roi_out->height` ではなく `roi_in->height` を誤渡し。④ `dt_mm_enable_flush_zero()` を `DT_OMP_FOR` の外（マスタースレッドのみ）で呼び、ワーカースレッドに FTZ が効かない。 | ① クリップ画素が 1〜9 個の画像で CPU/GPU 出力を比較。② `preserve_color != EUCLIDEAN_NORM_V1` かつ HQ 再構築 ON で CPU/GPU 比較。③ `v1`–`v3` かつ `roi_in->height != roi_out->height` のパイプライン条件。 |
| **B-09** | Low (Dead Code / Perf) | `src/iop/colorout.c:477` | `if(is_linear || 1)` の定数真により 1 パス統合処理 `_transform_cmatrix_tonecurve()` が完全に死コード化され、常に 2 パス（Pass 1 non-temporal store → Pass 2 DRAM 全再読込）を強制している。 | 非線形出力プロファイル（sRGB 等）で CPU 実行し `colorout` を通す全ケースで再現。 |
| **B-10** | Low (Log) | `src/iop/demosaic.c:623-624` | `dt_print` のフォーマット引数 `avail` と `untiled_avail` が入れ替わっている。 | `-d memory` / `-d tiling` で `demosaic` のメモリ計算ログを出力する。 |

> なお、ツール側の確定バグとして `tools/phase1/parse_perf.py:28-30` のタイリング正規表現不一致（5.6.2 の `default *tiled* cl_ptp` および `process *tiled* roi` を取りこぼし `tiling_tiles=0` となる問題）を確認し、§4 にて修正・検証した。

### 3.2 未確定事項（仮説・実機ログ追加確認が必要なもの）

| ID | 対象 | 仮説と未確定の理由 | 確定のための確認手順 |
| :--- | :--- | :--- | :--- |
| **U-01** | `colorin` 0.487s 単発スパイク | CPU 経路の「2 本目 1.63 GB キャッシュライン初回ページフォルト（確定メカニズム）」と、GPU 経路の「`demosaic` RCD ~6.9 GB 解放直後の WDDM 回収／7 個の小バッファ転送／H2D 転送」のどちらが Phase 1 の単発 0.487s に該当したかは、実測生ログの `processed 'colorin' on (GPU\|CPU)` 出力を手元で未確認のため未確定。 | 該当ログの `colorin` 行の `(GPU\|CPU)` 値を確認し、`-d perf -d opencl -d pipe` を付けて 3 回連続実行（初回 vs 2 回目以降）を比較する。 |
| **U-02** | `filmicrgb` CPU の 13/20 コア律速比 | `schedule(static)` による 8P+12E 偏り、Windows ページフォルト競合、DRAM 帯域飽和の 3 要因のうち、どの比率が支配的かは静的解析のみでは定量確定できない。 | `filmicrgb` の OpenMP スケジュールを `OMP_SCHEDULE=guided`（またはコード側 `schedule(guided)`）へ切り替えた実験で、コア稼働率と実行時間の変化を実測する。 |
| **U-03** | OpenCL ~85ms フロアの内訳比 | 毎モジュールの `clCreateImage`/`clReleaseMemObject`（1.63 GB WDDM 確保・破棄）と、Export 強制 `clFinish()` + `-d perf` イベントプロファイリング回収のそれぞれの寄与ミリ秒比率はドライバ依存であり実測が必要。 | `-d perf` のみ vs `-d perf -d opencl`（および `opencl_use_events` 有無）で軽量モジュール（`colorbalance` / `agx` 等）の所要時間差を計測する。 |

---

## 4. 最適化候補一覧（期待効果順）

| 優先度 | 対象・変更概要 | 遅い根拠（`file:line`） | 期待効果（GFX 102MP 基準） | デスクトップ機 `#006` 検証手順 |
| :--- | :--- | :--- | :--- | :--- |
| **OPT-1** | **`filmicrgb` OpenCL タイリング係数・overlap バグ修正（B-02）**<br>`factor_cl = run_fast ? 2.25f : 9.0f;`、`overlap = run_fast ? 0 : max_filter_radius;` に修正。さらに `enable_highlight_reconstruction == FALSE` 時も `run_fast` 扱い（または専用フラグ）に統一。 | `src/iop/filmicrgb.c:2073, 2078`<br>`src/develop/tiling.c:1344-1608` | **最大・即効（数行修正）**<br>ハイライト復元 OFF 時、`filmicrgb` GPU が `1×3` タイリング（4.06s）→ 非タイリング（~0.1–0.3s 級）へ激減。連鎖していた `colorout` 0.615s スパイクも同時解消。 | `tools/phase1/run_bench.ps1` で `filmicrgb` ON（復元 OFF / ON 両方）を `-d perf -d opencl -d tiling` で 3 回計測し、修正済み `parse_perf.py` で `tiling_tiles` が `3 → 0`、`filmicrgb` / `colorout` / `TOTAL_PIXELPIPE` の短縮を確認。 |
| **OPT-2** | **OpenCL Export パイプの GPU 画像ピンポン再利用＋毎モジュール `clFinish()` 廃止**<br>`dt_dev_pixelpipe_t` に 2 枚の再利用可能な `cl_mem` 画像スロットを持たせてピンポン運用し、`dt_opencl_finish_sync_pipe` (`opencl.c:1754`) の `exporting` 無条件 `clFinish()` を最終段または明示同期点のみへ変更（`-d perf` 計測時のみ同期オプション化）。 | `src/develop/pixelpipe_hb.c:2368, 2514, 2783`<br>`src/common/opencl.c:1754-1767, 3312, 3409` | **大（全 GPU パイプ底上げ）**<br>モジュール毎 ~85ms の WDDM 確保・同期フロアを ~10–15ms 以下へ圧縮。default / AgX / filmic 全パイプで **0.5–1.0s 級短縮**（10〜15 モジュール × ~65ms）。 | `run_bench.ps1` の default / AgX / filmic 全 3 条件を GPU で 5 回計測。`parse_perf.py` で軽量モジュール群のフロア時間と `TOTAL_PIXELPIPE` の中央値変化、および出力画像差分（PSNR/SSIM または SHA256）を検証。 |
| **OPT-3** | **`filmicrgb` CPU メモリ・wavelet・OpenMP・色空間最適化**<br>① `filmicrgb.c:2133` の `reconstructed` 無条件確保を `recover_highlights` 確定後のみに遅延＋`mask` NULL チェック（B-01/B-04）。<br>② `reconstruct_highlights()` の 2 回実行で `LF_even/LF_odd/HF_RGB`（4.89 GB）を再利用し再確保を廃止。<br>③ `filmicrgb.c:1358-1367` を既存の融合関数 `bspline.h:179` `decompose_2D_Bspline()` へ置換（DRAM トラフィック ~98 GB 削減）。<br>④ `filmicrgb` 内ループへ `schedule(guided)` 適用。<br>⑤ `gamut_check_RGB`（`1652-1689`）で `min_pix >= 0.f` 時の不要な `Ych→RGB→Ych` 往復をスキップ＋`filmic_v5` の高速ベクトル化 `log2`/`pow` 適用。 | `src/iop/filmicrgb.c:1292-1297, 1358-1367, 1652-1689, 1946-2004, 2109-2179`<br>`src/common/bspline.h:179`<br>`src/common/darktable.h:131-132` | **大（CPU 最遅ボトルネック）**<br>`filmicrgb` CPU **7.1s → 2.5–4.0s 級**、CPU 稼働率 13/20 → 17–19/20、ピークワーキングセット ~12 GB → 4–6 GB 削減（ハイライト復元 OFF 時 ~3.7 GB）。 | `run_bench.ps1` で OpenCL OFF（CPU のみ）の `filmicrgb` ON 条件＋`--bench-module filmicrgb` を 3 回計測。`parse_perf.py` の `seconds`・`peak_rss_mb` と出力の数値誤差（最大画素差 < 1e-5 確認）を検証。 |
| **OPT-4** | **`demosaic` GPU RCD バッファ再利用／結合（または 102MP 閾値での CPU 自動選択）**<br>`process_rcd_cl` 内の 8×407 MB バッファ（`VH_dir`/`PQ_dir`/`VP_diff`/`HQ_diff` 等）の寿命が重ならないものをエイリアス／デバイスプール化、または高解像度×高速 CPU 環境での CPU 優先ヒューリスティック導入。 | `src/iop/demosaicing/rcd.c:425-550`<br>`src/iop/demosaic.c:572` | **中（全パイプ共通）**<br>`demosaic` GPU **0.27–0.49s → 0.14–0.17s 級**（0.13–0.32s 短縮）。 | `run_bench.ps1` で GPU パイプの `demosaic` 単体時間および `--bench-module demosaic` を 5 回計測し、CPU 実測（0.14–0.17s）との比較および出力一致を確認。 |
| **OPT-5** | **エクスポート直列フェーズ並列化・ゼロコピー・インライン EXIF**<br>① `imageio.c:1405-1461` の 8bit/16bit 変換を 2 バッファまたは OpenMP 並列化。<br>② `format/jpeg.c:278-281` で libjpeg-turbo の `JCS_EXT_RGBX`/`BGRX` を直接渡し 1 行コピー＋`imageio.c:1438` の BGRA→RGBX スワップを廃止、`optimize_coding` の見直し。<br>③ `format/jpeg.c:286-288` で `jpeg_write_marker()` によるインライン EXIF 書込みを採用し JPEG 3 重書き換えを 1 回へ削減。<br>④ `imageio_rawspeed.cc:405` の 203 MB 単スレッド `memcpy` を OpenMP 並列コピー化。 | `src/imageio/imageio.c:1405-1461, 1504-1527`<br>`src/imageio/format/jpeg.c:206-213, 272-288`<br>`src/imageio/imageio_rawspeed.cc:405` | **中（全パイプのウォールクロック短縮）**<br>`TOTAL_PIXELPIPE` 外の直列区間（読込＋後処理＋JPEG 書き出し）を **0.3–0.8s 級短縮**、ディスク I/O 量を 1/3 化。 | `run_bench.ps1` のプロセス全体経過時間（wall-clock）と `TOTAL_PIXELPIPE` の差分（= 非パイプライン直列時間）を前後比較。出力 JPEG の EXIF/XMP タグ欠落がないことを `exiftool` で検証。 |
| **OPT-6** | **補助最適化群（タイリング並列コピー・LUT キャッシュ・`colorout` 1 パス化）**<br>① `src/develop/tiling.c:1591` のコメントアウトされた `// DT_OMP_FOR` を解禁（pinned 出力コピー並列化）。<br>② `colorin.c:697-712`・`colorout.c:335-345` の 256×256 LUT 画像等を `piece->data` 単位で GPU キャッシュ化。<br>③ `colorout.c:477` の `if(is_linear \|\| 1)` を `if(is_linear)` へ戻し 1 パス化（B-09）。 | `src/develop/tiling.c:1591-1595`<br>`src/iop/colorin.c:697-712`<br>`src/iop/colorout.c:335-345, 477` | **小〜中**<br>タイリング発生時のコピー時間削減、`colorin`/`colorout` の小転送オーバーヘッド削減および CPU 帯域半減。 | `run_bench.ps1` で `filmicrgb` ハイライト復元 ON（タイリングあり）と CPU パイプの `colorin`/`colorout` 時間を 3 回比較し、出力一致を確認。 |

---

## 5. §4 `tools/phase1/parse_perf.py` 修正と単体検証記録

### 5.1 原因と修正内容

darktable 5.6.2 の `src/develop/tiling.c` が出力するタイリングログ行は以下 4 パターンである。

- `src/develop/tiling.c:720`（CPU ptp）: `default *tiled* ptp ... %dx%d tiles, size=%dx%d, overlap=%d`
- `src/develop/tiling.c:977`（CPU roi）: `process *tiled* roi ... %dx%d tiles, size=%dx%d`
- `src/develop/tiling.c:1472`（OpenCL ptp）: `default *tiled* cl_ptp ... %dx%d tiles%s, size=%dx%d, overlap=%d`
- `src/develop/tiling.c:1787`（OpenCL roi）: `process *tiled* roi ... %dx%d tiles%s, size=%dx%d`

旧 `tools/phase1/parse_perf.py:28-30` は `default *tiled* ptp` のみ（または `tiling` を含む行のみ）を対象としていたため、OpenCL 実ログの `default *tiled* cl_ptp` および ROI タイリングの `process *tiled* roi` にマッチせず `tiling_tiles=0` となっていた。

**適用差分（`tools/phase1/parse_perf.py:28-30`）**:
```diff
 TILING_PT_RE = re.compile(
-    r"(?:default \*tiled\* ptp|tiling).*?(\d+)\s*x\s*(\d+)\s*tiles"
+    r"(?:(?:default|process)\s+\*tiled\*\s+(?:cl_)?(?:ptp|roi)|tiling).*?(\d+)\s*x\s*(\d+)\s*tiles"
 )
```

### 5.2 合成ログ行による単体検証結果

`parse_single_log()` および CLI エントリポイント `main()` に対し、以下 6 パターンの合成ログを用いて検証を実施した。

| ケース | 入力ログのタイリング行（抜粋） | 期待 `tiling_tiles` | 実測 `tiling_tiles` | 判定 |
| :--- | :--- | :---: | :---: | :---: |
| `case1_cl_ptp_1x3.log` | `default *tiled* cl_ptp export filmicrgb ... 1x3 tiles, pinned, size=8736x4192, overlap=1024` | `3` | `3` | PASS |
| `case2_cpu_ptp_1x2.log` | `default *tiled* ptp export filmicrgb ... 1x2 tiles, size=11648x4368, overlap=1024` | `2` | `2` | PASS |
| `case3_roi_2x2.log` | `process *tiled* roi export lens ... 2x2 tiles, pinned, size=5824x4368` | `4` | `4` | PASS |
| `case4_multi_tiled_7.log` | `default *tiled* cl_ptp ... 1x3 tiles` + `process *tiled* roi ... 2x2 tiles` | `7` | `7` | PASS |
| `case5_aborted_no_fp.log` | `[default_process_tiling_cl_ptp] ... gave up tiling ... too many tiles: 100 x 100` | `0` | `0` | PASS（誤検知なし） |
| `case6_untiled_0.log` | タイリング行なし（`agx` GPU 0.085s） | `0` | `0` | PASS |

**検証実行出力**:
```text
PASS case1_cl_ptp_1x3.log: rows=2, tiling_tiles=3, first_mod=filmicrgb, opencl=ON_GPU
PASS case2_cpu_ptp_1x2.log: rows=1, tiling_tiles=2, first_mod=filmicrgb, opencl=OFF
PASS case3_roi_2x2.log: rows=1, tiling_tiles=4, first_mod=lens, opencl=ON_GPU
PASS case4_multi_tiled_7.log: rows=1, tiling_tiles=7, first_mod=filmicrgb, opencl=ON_GPU
PASS case5_aborted_no_fp.log: rows=1, tiling_tiles=0, first_mod=colorin, opencl=ON_GPU
PASS case6_untiled_0.log: rows=1, tiling_tiles=0, first_mod=agx, opencl=ON_GPU
[DONE] Parsed 6 log(s), appended 7 rows -> .../scores.csv
CLI_PASS: total_csv_rows=7
```
