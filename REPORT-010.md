# TALBOT Phase 1 深掘り調査報告：欠陥パターンの横展開（指示書 #010）

- **対象リポジトリ**: `github.com/suica10/talbot`（darktable 5.6.2 系）
- **基準コミット**: `d152bc1` (`origin/talbot/phase1-toolkit`)
- **作業ブランチ**: `talbot/phase1-survey-010`（`talbot/phase1-survey-009` には一切触れていない）
- **調査性質**: **調査のみ・コード変更ゼロ**（ビルド・テスト未実施、AI/ONNX サブシステムおよび #009 U-01〜U-03 は対象外）
- **#009 との重複排除**: `REPORT-009.md` 報告済みの `filmicrgb.c`（B-01〜B-04, B-06, B-08）、`imageio_jpeg.c:298,560`（B-06）、`format/jpeg.c`（B-05）、`colorout.c:477`（B-09）、`demosaic.c:623-624`（B-10）、`tiling.c:1437-1469`（B-07）は重複記載せず参照のみとした。

---

## 1. スイープ網羅性サマリ（確認済み・所見なし一覧含む）

### 1.1 対象 A: `process_cl` を持つ全 73 IOP モジュール網羅表（`filmicrgb.c` 除外、`agx.c`/`sigmoid.c` 含む）

| # | モジュール (`src/iop/`) | 判定 | 所見 ID（確定 / 未確定） |
|---:|---|---|---|
| 1 | `agx.c` (+ `agx.cl`) | 所見あり | `P2-02`, `P2-25`, `P3-08`, `P6-02`, `U-01` |
| 2 | `ashift.c` | 確認済み・所見なし | — |
| 3 | `atrous.c` | 所見あり | `P3-02` |
| 4 | `basecurve.c` | 所見あり | `P3-01`, `P3-03`, `P4-08` |
| 5 | `basicadj.c` | 所見あり | `P2-14`, `P3-01`, `P5-25` |
| 6 | `bilat.c` | 確認済み・所見なし | — |
| 7 | `bloom.c` | 確認済み・所見なし | — |
| 8 | `blurs.c` | 所見あり（P5 のみ） | `P5-C3`（CPU/GPU parity は所見なし） |
| 9 | `borders.c` | 確認済み・所見なし | — |
| 10 | `censorize.c` | 確認済み・所見なし | `process_cl` は `#if FALSE` 未実装 |
| 11 | `channelmixer.c` | 確認済み・所見なし | — |
| 12 | `channelmixerrgb.c` | 所見あり | `P2-15` |
| 13 | `clipping.c` | 所見あり | `P2-16` |
| 14 | `colisa.c` | 確認済み・所見なし | — |
| 15 | `colorbalance.c` | 確認済み・所見なし | — |
| 16 | `colorbalancergb.c` | 確認済み・所見なし | — |
| 17 | `colorchecker.c` | 所見あり | `P3-04` |
| 18 | `colorcontrast.c` | 確認済み・所見なし | — |
| 19 | `colorcorrection.c` | 確認済み・所見なし | — |
| 20 | `colorequal.c` | 確認済み・所見なし | — |
| 21 | `colorharmonizer.c` | 確認済み・所見なし | — |
| 22 | `colorin.c` | 所見あり | `P2-17`, `P2-18` |
| 23 | `colorize.c` | 確認済み・所見なし | — |
| 24 | `colormapping.c` | 所見あり | `P3-05`, `P4-08`, `P5-26` |
| 25 | `colorout.c` | 確認済み・所見なし | #009 B-09 以外の parity は一致 |
| 26 | `colorreconstruction.c` | 所見あり | `P2-06`, `P2-19`, `U-03` |
| 27 | `colorzones.c` | 確認済み・所見なし | — |
| 28 | `crop.c` | 確認済み・所見なし | — |
| 29 | `demosaic.c` (+ `demosaicing/*.c`) | 所見あり | `P2-11`, `P2-12`, `P5-14`〜`P5-19`, `U-04`（#009 B-10 除外） |
| 30 | `denoiseprofile.c` | 所見あり | `P1-02`, `P2-22` |
| 31 | `diffuse.c` | 確認済み・所見なし | — |
| 32 | `exposure.c` | 確認済み・所見なし | — |
| 33 | `filmic.c` | 所見あり | `P2-23` |
| 34 | `finalscale.c` | 確認済み・所見なし | — |
| 35 | `flip.c` | 確認済み・所見なし | — |
| 36 | `globaltonemap.c` | 所見あり（未確定のみ） | `U-05` |
| 37 | `graduatednd.c` | 所見あり（未確定のみ） | `U-06` |
| 38 | `hazeremoval.c` | 所見あり | `P3-06`, `P4-08` |
| 39 | `highlights.c` (+ `hlreconstruct/*.c`) | 所見あり | `P1-03`, `P2-01`, `P2-13`, `P2-26`, `P2-27`, `P5-C3` |
| 40 | `highpass.c` | 確認済み・所見なし | — |
| 41 | `invert.c` | 所見あり | `P2-28`, `P2-29`, `P2-30` |
| 42 | `lens.cc` | 所見あり | `P2-24`, `P3-07`, `P5-21` |
| 43 | `levels.c` | 所見あり | `P2-05`, `P5-28` |
| 44 | `liquify.c` | 所見あり | `P2-07`, `P2-08`, `P5-C3` |
| 45 | `lowlight.c` | 確認済み・所見なし | — |
| 46 | `lowpass.c` | 確認済み・所見なし | — |
| 47 | `lut3d.c` | 所見あり（未確定のみ） | `U-07` |
| 48 | `mask_manager.c` | 確認済み・所見なし | — |
| 49 | `monochrome.c` | 所見あり | `P5-28`, `U-05` |
| 50 | `negadoctor.c` | 確認済み・所見なし | — |
| 51 | `nlmeans.c` | 確認済み・所見なし | — |
| 52 | `overexposed.c` | 所見あり | `P2-09`, `P4-06`, `P6-01` |
| 53 | `overlay.c` | 確認済み・所見なし | — |
| 54 | `primaries.c` | 所見あり（P5 のみ） | `P5-20`（CPU/GPU parity は所見なし） |
| 55 | `profile_gamma.c` | 所見あり | `P2-20` |
| 56 | `rasterfile.c` | 確認済み・所見なし | — |
| 57 | `rawoverexposed.c` | 所見あり | `P2-10`, `P4-08` |
| 58 | `rawprepare.c` | 所見あり（P5 のみ） | `P5-C3`（CPU/GPU parity は所見なし） |
| 59 | `relight.c` | 確認済み・所見なし | — |
| 60 | `retouch.c` | 所見あり | `P2-21`, `P2-31`, `P4-07`, `P4-08`, `P5-22` |
| 61 | `rgbcurve.c` | 所見あり | `P2-32`, `P5-28` |
| 62 | `rgblevels.c` | 所見あり | `P3-01`, `P5-27` |
| 63 | `shadhi.c` | 所見あり | `P2-33` |
| 64 | `sharpen.c` | 確認済み・所見なし | — |
| 65 | `sigmoid.c` (+ `sigmoid.cl`) | 所見あり | `P2-03`, `P3-09`, `P6-03` |
| 66 | `soften.c` | 所見あり | `P3-10` |
| 67 | `splittoning.c` | 所見あり（P5 のみ） | `P5-28`（CPU/GPU parity は所見なし） |
| 68 | `temperature.c` | 確認済み・所見なし | — |
| 69 | `tonecurve.c` | 所見あり | `P2-32`, `P4-08`, `P5-28` |
| 70 | `velvia.c` | 確認済み・所見なし | — |
| 71 | `vibrance.c` | 所見あり（P5 のみ） | `P5-28`（CPU/GPU parity は所見なし） |
| 72 | `vignette.c` | 所見あり | `P2-04` |
| 73 | `zonesystem.c` | 確認済み・所見なし | — |

### 1.2 対象 B: 32-bit サイズ演算スイープ網羅表（計 223 ファイル）

| ディレクトリ | 走査ファイル数 | 102MP 以下で発火 | 119MP–537MP で発火 | >537MP で発火 | 安全確認済み主要箇所 |
|---|---:|---:|---:|---:|---|
| `src/imageio/` | 63 | **0 件** | 8 箇所 (`P5-01`, `P5-03`〜`P5-09`) | `pdf.c`, `jxl.c`, `imageio_dng.c` | `avif`/`heif`/`exr.cc`/`pfm`/`qoi`/`rgbe`/`imageio_png`/`imageio_libraw`/`storage/*`/`imageio_webp` (16383 上限) |
| `src/develop/` | 41 | **0 件** | 5 箇所 (`P5-02` **134.2MP**, `P5-10`〜`P5-12`) | `pixelpipe_hb.c`, `blend.c`, `imageop_math.c`, `masks/*` | `blends/*`, `borders_helper.c`, `pixelpipe_hb.c` の `size_t bpp` 経路 |
| `src/iop/` | 119 | **0 件** | 21 ファイル (`P5-13`〜`P5-28`) | `colortransfer.c` + 2.15GP/4.29GP 群 | `basecurve`, `bilateral.cc`, `cacorrectrgb`, `censorize`, `channelmixerrgb`, `diffuse`, `hlreconstruct/laplacian`, `lut3d`, `sharpen` |

### 1.3 対象 C: ImageIO 書出しエラー経路網羅表（JPEG は #009 済み）

| フォーマット | Writer ファイル | 対になる `imageio_*` | 判定 | 所見 ID |
|---|---|---|---|---|
| PNG | `src/imageio/format/png.c` | `imageio_png.c`（読込専用確認済み） | 所見あり | `P4-04` |
| TIFF | `src/imageio/format/tiff.c` | `imageio_tiff.c`（読込専用確認済み） | 所見あり | `P1-01`, `P3-11`, `P4-05`, `P5-06` |
| WebP | `src/imageio/format/webp.c` | `imageio_webp.c`（読込専用確認済み） | 所見あり | `P4-01`, `P4-02`, `P3-12` |
| JXL | `src/imageio/format/jxl.c` | `imageio_jpegxl.c`（読込専用確認済み） | 所見あり | `P4-03`, `P3-13`, `P5-31`, `U-09` |
| EXR | `src/imageio/format/exr.cc` | `imageio_exr.cc`（読込専用確認済み） | 所見あり | `P4-09`, `P4-10`, `P4-11`, `U-08` |

### 1.4 対象 D: 兄弟トーンマッパー (`agx.c` / `sigmoid.c`) P1–P6 チェックリスト

| チェック項目 | `src/iop/agx.c` + `data/kernels/agx.cl` | `src/iop/sigmoid.c` + `data/kernels/sigmoid.cl` |
|---|---|---|
| **P1** `tiling_callback` | 確認済み・所見なし（未定義、1:1 既定） | 確認済み・所見なし（未定義、1:1 既定） |
| **P2** CPU/GPU parity | **確定バグあり**（`P2-02` `cl_mem` 誤渡し・`P2-25` `lift==-1` ゼロ除算）+ `U-01`（数式本体は一致） | **確定バグあり**（`P2-03` `colors!=4` 未検証 OOB；数式本体は一致） |
| **P3** alloc / 大容量確保 | **確定（軽微）** `P3-08`（大容量一時確保なし） | **確定（軽微）** `P3-09`（大容量一時確保なし） |
| **P4** エラー経路リーク | 確認済み・所見なし（`cleanup:` で全解放） | 確認済み・所見なし（`cleanup:` で全解放） |
| **P5** 32-bit オーバーフロー | 確認済み・所見なし（`size_t` 使用） | 確認済み・所見なし（`size_t` 使用） |
| **P6** 定数真・死コード | **確定（軽微）** `P6-02` | **確定（軽微）** `P6-03`（不要 GPU 転送） |

### 1.5 対象 E: キャッシュ整合性・XMP 読込堅牢性

| 対象 | 閲覧ファイル | 判定 | 所見 ID |
|---|---|---|---|
| Pixelpipe キャッシュ無効化 | `src/develop/pixelpipe_cache.c` | 確認済み（無害タイポ L469 のみ） | `E-00`（軽微注記） |
| Mipmap キャッシュ整合性 | `src/common/mipmap_cache.c`, `src/common/cache.c`, `src/views/darkroom.c` | **確定バグあり（重大）** | `E-01`, `E-02`, `P1-04` |
| XMP 履歴読込堅牢性 | `src/common/exif.cc`, `src/common/history.c` | **確定バグあり（重大）** | `E-03`, `E-04` |

---

## 2. パターン別 確定バグ一覧（P1–P6 + Part E）

### パターン P1: コピペ定数・引数・ロジック誤記

#### **[P1-01] [Critical / Heap Overflow] `format/tiff.c`: マルチマスク書出し時の `rowdata` 縮小によるヒープバッファオーバーフロー**
- **箇所**: `src/imageio/format/tiff.c:250-251, 386-400, 447-452, 456-535`
- **仕組み**: `rowdata` は初期確保時に `d->global.width` 画素分を確保する。マスクループ内で 1 つ目のマスクが `dt_dev_get_raster_mask() == NULL` を返すと `w = 8` (`missing_raster_mask_w`) となり、L447 `if(w != d->global.width)` が真になって `rowdata` を **8 画素分へ縮小再確保**する。続く 2 つ目の有効なマスクでは `w = d->global.width` に戻るため `if(w != d->global.width)` が **偽** となり、`rowdata` が 8 画素のまま全幅 `d->global.width` 画素を書き込んでヒープを破壊する。加えて `dt_dev_get_raster_mask()` が無効モジュールのハッシュエントリを `g_hash_table_remove` で削除する（`pixelpipe_hb.c:3614`）ため `GHashTableIter` 走査中のコンテナ破壊も併発する。
- **再現条件**: 幅 > 8 px の画像で `export_masks = TRUE` として TIFF 出力し、前段に無効化されたモジュールの残留ラスターマスク（`NULL` 返却）、後段に有効なラスターマスクが存在する状態にする。

#### **[P1-02] [Medium] `denoiseprofile.c`: `reduce_second` のワークグループ最適化に `reduce_first` を誤指定**
- **箇所**: `src/iop/denoiseprofile.c:2269, 2430` (`process_wavelets_cl`)
- **仕組み**: `dt_opencl_local_buffer_opt(devid, gd->kernel_denoiseprofile_reduce_first, &slocopt);` の結果を `kernel_denoiseprofile_reduce_second` 起動時の `slocopt` として使用している。
- **再現条件**: `reduce_second` の最大ワークグループサイズが `reduce_first` より小さい OpenCL デバイスで `denoiseprofile` の wavelets モードを実行 → `CL_INVALID_WORK_GROUP_SIZE` で CPU フォールバック。

#### **[P1-03] [Medium] `hlreconstruct/opposed.c`: `_process_linear_opposed` でチャンネル添字 `+ c` 欠落**
- **箇所**: `src/iop/hlreconstruct/opposed.c:131-138`
- **仕組み**: `for_three_channels(c) { if((input[idx] >= clips[c]) ...)` と常に Red チャンネル `input[idx]` を全 3 チャンネルのクリップ閾値と比較している（正しくは `input[idx + c]`）。
- **再現条件**: Linear RAW / sRAW (`filters == 0`) で highlight reconstruction に `inpaint opposed` を使用し、G/B のみ（または R のみ）がクリップする領域を処理する。

#### **[P1-04] [Medium] `mipmap_cache.c`: ディスクキャッシュ存在確認に `imgid` ではなく `key` を誤渡し（＋ `!` 反転）**
- **箇所**: `src/common/mipmap_cache.c:953-956, 1209-1213`（対比: `_get_key` L325-331、実際のファイル名生成 L535/608/642）
- **仕組み**: ディスク上のサムネイルは `<imgid>.jpg` で保存されるが、L954・L1211 はビットパック済みの `key = (mip << 28) | ((imgid - 1) & 0xfffffff)` を渡している。`mip > 0` では常に存在しないファイル名を参照し、`mip == 0` では `imgid - 1`（別画像）を参照する。さらに L1212 はコメントと逆に否定 `!` が抜けている。
- **再現条件**: `cache_disk_backend` 有効環境で `DT_MIPMAP_PREFETCH_DISK` または `DT_MIPMAP_BEST_EFFORT` のキャッシュミスが発生する任意の操作。

---

### パターン P2: CPU / GPU 意味論の乖離（および入力フォーマット未検証・数値異常）

#### **[P2-01] [Critical / GPU OOB & 破損] `hlreconstruct/laplacian.c`: Guided Laplacian OpenCL で 1/16 サイズ `temp` をフル解像度マスクとして使用**
- **箇所**: CPU `src/iop/hlreconstruct/laplacian.c:618-619, 651-652` vs GPU `src/iop/hlreconstruct/laplacian.c:804-808, 832, 848-856` + `data/kernels/basic.cl:744-874, 903-924`
- **仕組み**: GPU 側 L832 は `temp` を 1/4×1/4 (`ds_sizes`) で確保しているのに、L848 `kernel_highlights_bilinear_and_mask` をフル解像度 `(width, height)` で起動し出力に `temp` を渡し（面積 15/16 が範囲外書込み）、さらに L853 `kernel_highlights_box_blur` もフル解像度で `temp` を `samplerA` (`CLK_ADDRESS_NONE`) 読出しするため **93.75% の画素が未定義/範囲外読出し**となりマスクが破綻する。
- **再現条件**: Bayer RAW で highlight reconstruction を `guided laplacians` に設定し OpenCL 有効で処理する。

#### **[P2-02] [Critical / Crash・UB] `agx.c`: `process_cl()` が `cl_mem` を CPU 専用関数 `dt_iop_have_required_input_format()` へ誤渡し**
- **箇所**: `src/iop/agx.c:2752-2755` → `src/develop/imageop.c:3950-3969`
- **仕組み**: `dt_iop_have_required_input_format(4, self, piece->colors, (void*)dev_in, (void*)dev_out, ...)` は `piece->colors != 4` のとき `ivoid`/`ovoid` をホスト側 `float *` とみなして `dt_iop_copy_image_roi()` で読み書きする。不透明な OpenCL `cl_mem` ハンドルを渡すと即時 **SEGV / ヒープ破壊** となる（他モジュール `filmicrgb.c:2364` 等は `if(piece->colors != 4)` で直接エラー返却）。
- **再現条件**: OpenCL 有効環境で `agx` モジュールをパイプライン上の `demosaic` より前（`piece->colors == 1`）へ移動して処理する。

#### **[P2-03] [High / Heap OOB] `sigmoid.c`: `process()` / `process_cl()` ともに `piece->colors == 4` 未検証**
- **箇所**: `src/iop/sigmoid.c:575, 713, 764-837`
- **仕組み**: `dt_iop_have_required_input_format(4, ...)` も `piece->colors != 4` チェックも欠如。`demosaic` より前に置かれると CPU 側で 1ch バッファに対し `4 * npixels` floats のヒープ範囲外読み書きを起こす。
- **再現条件**: `sigmoid` モジュールを `demosaic` より前へドラッグ移動して有効化する。

#### **[P2-04] [High] `vignette.c`: CPU の余弦フォールオフ補間が `if(dither != 0.0f)` 内に誤配置され既定設定で最大 10.4% 乖離**
- **箇所**: CPU `src/iop/vignette.c:796-810` vs GPU `data/kernels/extended.cl:328-335`
- **仕組み**: CPU L803–809 は `weight = 0.5f - cosf(M_PI_F * weight) / 2.0f;` を `else if(dither != 0.0f)` の内側に入れているため、既定の `dithering = DITHER_OFF`（`vignette.c:71`）では線形ランプになる。一方 GPU は常にコサイン S 字カーブを適用し、遷移帯で最大 10.4% の重み差が生じる。
- **再現条件**: `vignette` モジュールを既定設定（ディザ OFF）のまま有効にして CPU と OpenCL を比較する。

#### **[P2-05] [High] `levels.c`: 暗部彩度保存の閾値と分母が CPU/GPU で 100 倍乖離**
- **箇所**: CPU `src/iop/levels.c:414, 429-432` vs GPU `data/kernels/basic.cl:3086-3087, 3104-3113`
- **仕組み**: CPU は `L > 0.01f` で分岐し `else` では `L_out / 0.01f` を乗算するが、GPU は `L_in = L / 100.0f > 0.01f`（つまり `L > 1.0f`、閾値 100 倍）で分岐し `else` では `L_out`（分母 `1.0`）を乗算するため、`L <= 1.0` の暗部有彩色画素で `a, b` が最大 100 倍食い違う。
- **再現条件**: `levels` でシャドウ持ち上げ・黒点調整を行い、`L <= 1.0` かつ `L_out > 0` の画素を CPU と OpenCL で比較する。

#### **[P2-06] [High] `colorreconstruction.cl`: `colorreconstruction_splat` で累積加算 `+=` が上書き `=` に誤記**
- **箇所**: CPU `src/iop/colorreconstruction.c:426-436` vs GPU `data/kernels/colorreconstruction.cl:141-158`（特に **L156**）
- **仕組み**: 同一グリッドセルに落ちる連続画素で `tmp += accum[li];` とすべき箇所が `tmp = accum[li];` となっており、最後の 1 画素以外がすべて破棄される（最後の画素がクリップ済みで `0` ならラン全体が消失）。
- **再現条件**: `colorreconstruction` を通常設定（`sigma_s > 1`）でハイライトクリップ領域を含む画像に適用し CPU/OpenCL を比較する。

#### **[P2-07] [High] `liquify.c`: OpenCL Bicubic カーネル係数 `a` の符号反転 (`+0.5f` vs `-0.5f`)**
- **箇所**: CPU `src/iop/liquify.c:1025, 1046` → `src/common/interpolation.c:193-258` (`a = -0.5f`) vs GPU `src/iop/liquify.c:1434-1440, 1482` (`bicubic(0.5f, ...)`)
- **仕組み**: Catmull-Rom 補間式に正の `+0.5f` を渡しており、外側ローブの符号が反転（`t=1.5` で CPU `-0.0625` vs GPU `+0.0625`）してボケ・歪みが生じる。
- **再現条件**: ワープ補間を `bicubic` に設定して `liquify` を OpenCL 実行する。

#### **[P2-08] [Medium / GPU OOB] `liquify.cl`: `kmix` の整数座標境界での 1-float バッファ範囲外読出し**
- **箇所**: `src/iop/liquify.c:1474, 1516` + `data/kernels/liquify.cl:37-46, 112-116`
- **仕組み**: `dev_kernel` は `a * resolution + 1` 要素確保（最大有効添字 `a * resolution`）。`in_pos` が厳密に整数かつ `i == a` のとき `idx = a * resolution` となり `mix(k[idx], k[idx+1], 0.0f)` が `k[a * resolution + 1]` を範囲外読出しする。
- **再現条件**: `liquify` でワープ先座標 `in_pos.x` または `in_pos.y` が厳密な整数値となる画素を OpenCL 処理する。

#### **[P2-09] [High] `overexposed`: GPU カーネルが色空間変換前の `pixel` から輝度を算出**
- **箇所**: CPU `src/iop/overexposed.c:179, 232, 259` vs GPU `data/kernels/basic.cl:3320, 3346, 3356`
- **仕組み**: CPU はヒストグラムプロファイルへ変換済みの `img_tmp` から輝度を計算するが、GPU は未変換の `pixel` を `get_rgb_matrix_luminance()` へ渡し、さらに変換済み `pixel_tmp` から未変換由来の `luminance` を減算している。
- **再現条件**: OpenCL 有効時、ヒストグラムプロファイルが表示/パイププロファイルと異なる状態でクリッピング警告（`GAMUT`/`LUMINANCE`/`SATURATION`）を表示する。

#### **[P2-10] [High] `rawoverexposed.c`: `MARK_SOLID` で `float4` カーネル引数に 8 バイトホストポインタ `CLARG(color)` を誤渡し**
- **箇所**: `src/iop/rawoverexposed.c:258, 328-333` vs `data/kernels/basic.cl:3419-3430`
- **仕組み**: `const float *color` に対し `CLARRAY(4, color)`（16 バイト）ではなく `CLARG(color)`（8 バイトポインタ値）を渡しており、`clSetKernelArg` が必ず `CL_INVALID_ARG_SIZE` で失敗して OpenCL が常時壊れる。
- **再現条件**: OpenCL 有効時、RAW overexposed 警告を「mark with solid color」モードに設定する。

#### **[P2-11] [High] `demosaic.c`: `!fullscale`（縮小ズーム/サムネイル）時のディスパッチ順・条件不一致**
- **箇所**: CPU `src/iop/demosaic.c:702-708` vs GPU `src/iop/demosaic.c:984-1000`
- **仕組み**: CPU は `PASSTHROUGH_MONOCHROME || PASSTHROUGH_COLOR` を最優先判定するが、GPU は `is_xtrans` を先に判定し、かつ `PASSTHROUGH_COLOR` 判定が欠落している。
- **再現条件**: X-Trans で passthrough 系、または Bayer で `PASSTHROUGH_COLOR` を選択し縮小表示する。

#### **[P2-12] [High] `demosaic.c` (`dual.c` + `blendop.cl`): `dual_thrs == 0.0f` で OpenCL がゼロ除算 → NaN/UB**
- **箇所**: CPU `src/iop/demosaicing/dual.c:44` & `src/develop/masks/detail.c:172` vs GPU `src/iop/demosaic.c:1141-1149`, `dual.c:105, 128-129`, `data/kernels/blendop.cl:1673-1679`
- **仕組み**: GPU に `dual_threshold <= 0.0f` の早期 return や `MAX(1e-7, threshold)` ガードが無く、`16.0f / 0.0f * 0.0f = NaN` → `dt_fast_expf(NaN)` の `(int)` キャスト UB がガウシアン経由で拡散する。
- **再現条件**: `RCD (dual)` または `Markesteijn 3-pass (dual)` でコントラスト閾値 `dual_thrs = 0.0` に設定し OpenCL 処理する。

#### **[P2-13] [High] `highlights.c`: Linear RAW (`filters == 0`) の LCh / Laplacian モードで GPU が単なる Clip を実行**
- **箇所**: CPU `src/iop/highlights.c:889-902` vs GPU `src/iop/highlights.c:594-600, 1036-1038`
- **仕組み**: `commit_params` は `OPPOSED && linear` のみ `process_cl_ready = FALSE` とし、`LCH`/`LAPLACIAN` では GPU 経路へ通すが、`process_cl:594` が `if(!filters)` で `kernel_highlights_4f_clip`（単純クリップ）を実行する。
- **再現条件**: Linear DNG / sRAW で `reconstruct in LCh` または `guided laplacians` を選択し OpenCL 処理する。

#### **その他 P2 確定所見一覧（`P2-14`〜`P2-33`）**

| ID | 重大度 | モジュール | 箇所（CPU vs GPU） | 欠陥の仕組み | 再現条件 |
|---|---|---|---|---|---|
| **P2-14** | Medium | `basicadj` | `basicadj.c:1528-1530` vs `basicadj.cl:157-160` | GPU が `fast_length(pixel - average)` で `pixel.w`（alpha）を `delta` に混入（正しくは `pixel.xyz`）。無彩色でも `delta != 0`。 | `basicadj` で `vibrance != 0` にして CPU/GPU 比較。 |
| **P2-15** | Medium | `channelmixerrgb` | `channelmixerrgb.c:732-736` vs `channelmixer.cl:130-131` | `CHANNELMIXERRGB_V_1` で CPU は `sqf(1 - output) * saturation`、GPU は二乗欠落の `dot(1 - output, saturation)`。`output > 1` で符号反転。 | 旧 v1 履歴かつ `saturation != 0` で CPU/GPU 比較。 |
| **P2-16** | Medium | `clipping` | `clipping.c:1060-1064` vs `basic.cl:1650-1656` | `clip_rotate_bilinear` が OpenCL `samplerf` 向けの `+ 0.5f` を加算せず X/Y とも 0.5px シフト（`ashift_bilinear:2536` は `+ 0.5f` あり）。 | 補間 bilinear＋legacy `clipping` で回転/リサイズ実行。 |
| **P2-17** | Medium | `colorin` | `colorin.c:741` vs `basic.cl:1339, 1390` | `blue_mapping` の `bound_Y` が CPU `0.5f` vs GPU `0.8f`（両カーネル）で青系暗部〜中間調のシフト量が最大 0.625 倍に乖離。 | legacy `colorin` v1/v2 (`blue_mapping` ON) の青系画素。 |
| **P2-18** | Medium | `colorin` | `colorin.c:753-791` vs `basic.cl:1322-1323, 1373-1374` | CPU `_process_cmatrix_bm` が引数 `corr`（late WB 補正）を完全に未使用。GPU は `corval * pixel` を適用するため WB が大きく乖離。 | `blue_mapping` ON＋モダン WB (`late_correction`) の組合せ。 |
| **P2-19** | Medium | `colorreconstruction` | `colorreconstruction.c:607` vs `1011` | GPU 側で `scale` の下限クランプ `fmaxf(..., 1.f)` が欠落し、100% 超拡大時に `sigma_s` が拡大率比例で増大。 | `colorreconstruction` ON で 200% 以上に拡大表示。 |
| **P2-20** | Medium | `profile_gamma` | `profile_gamma.c:278-289` vs `basic.cl:3626-3628` | Log モードで CPU は `/ grey` 後に `< noise` クランプ、GPU は `i < noise` を先にクランプするため `noise*grey <= i < noise` の暗部に段差発生。 | `PROFILEGAMMA_LOG`、`shadows_range < -16 - log2(grey)` かつ暗部画素。 |
| **P2-21** | Medium | `retouch` | `retouch.c:3491-3522` vs `4206-4271`, `retouch.cl:191-218` | Bilateral Blur で CPU は `work_profile` 変換後に線形 RGB でマスク合成、GPU は固定 sRGB→Lab 変換後に非線形 Lab 空間でマスク合成。 | `retouch` Bilateral Blur＋既定 Linear Rec2020 またはフェザー/不透明度 < 100%。 |
| **P2-22** | Medium | `denoiseprofile` | `denoiseprofile.c:1120, 1200` vs `denoiseprofile.cl:359, 408, 443` | VST v2 逆変換で CPU は負値保持、GPU は `fmax(..., 0.f)` で負シャドウ値を 0 クランプ。 | 既定 `use_new_vst`・`b > 0` の極暗部負値画素。 |
| **P2-23** | Medium | `filmic` (v1) | `filmic.c:441-443, 467` vs `filmic.cl:101-104, 121-124` | `EPS = 2^-16` の適用位置が CPU（正規化後）vs GPU（対数前）で異なり、`black_source < -16` の黒画素が GPU で灰色（最大 ~0.33）に浮く。 | legacy `filmic` で `black_point_source < -16.0` の黒画素。 |
| **P2-24** | Low-Med | `lens.cc` | `lens.cc:2777-2778` vs `basic.cl:2822-2825` | Embedded Metadata 周辺光量補正で CPU は `for_each_channel(c)` が alpha/mask (`c=3`) も除算、GPU は `pixel.w` を保存・復元。 | Embedded Metadata 周辺光量補正＋マスク表示 ON。 |
| **P2-25** | Medium | `agx` (共通) | `agx.c:100, 640-649` & `agx.cl:135-140` | `$MIN: -1.f` を許容する `look_lift` に対し `slope / (1.f + lift)` を無ガード計算 → `lift == -1.0f` で CPU/GPU 双方 NaN/`-inf`。 | AgX の Look `lift` を最小値 `-1.0` に設定。 |
| **P2-26** | Medium | `highlights` | `highlights.c:904, 997` vs `683` | ラスターマスク生成時のクリップ閾値に GPU 側だけ `highlights_clip_magics[dmode]` 乗算が欠落（生の `d->clip` を渡す）。 | `highlights` 出力ラスターマスクを下流モジュールで使用。 |
| **P2-27** | Medium | `highlights` | `highlights.c:894-895` vs `695-696` | `filters == 0` Clip モードの `processed_maximum` 更新が CPU は `get_processed_minimum`、GPU は `get_processed_maximum` と逆。 | `filters == 0` かつ `processed_maximum` の R/G/B 不均一画像で Clip。 |
| **P2-28** | High (OOB) | `invert` | `invert.c:371-383` vs `basic.cl:184` | 4-Bayer (`DT_IMAGE_4BAYER`) で 4ch 計算しながら `dev_color` を `sizeof(float)*3` しか転送せず `c==3` で GPU 範囲外読出し。 | 4 色 Bayer (CYGM/RGBE) RAW で `invert` OpenCL 実行。 |
| **P2-29** | Medium | `invert` | `invert.c:294, 334` vs `393-396` | GPU `finish:` が `filters == 0` やエラー時も含め無条件に `processed_maximum = 1.0f` を上書き → OpenCL 失敗後の CPU フォールバック先で反転色が破壊される。 | `filters == 0` かつ `processed_maximum != 1.0`、またはモザイク画像で OpenCL 失敗後 CPU フォールバック。 |
| **P2-30** | Medium | `invert` | `invert.c:337-353` vs `basic.cl:190-203` | 非モザイク (`filters == 0`) で CPU はクランプ無し、GPU (`invert_4f`) は `[0, 1]` クランプ。 | 非モザイク画像で `color[c] - in[c]` が `[0, 1]` 外の画素。 |
| **P2-31** | Medium | `retouch` | `retouch.c:3813-3824` vs `4624-4640` | GPU `process_cl` に `|| display_wavelet_scale` が欠落し、ウェーブレットスケール表示時に `PASSTHRU`/`bypass_blendif` が設定されない。 | OpenCL 有効＋ブレンドマスク有りで「display wavelet scale」ON。 |
| **P2-32** | High | `rgbcurve` & `tonecurve` | `rgbcurve.c:1888`, `tonecurve.c:395` vs `color_conversion.h:77-92` | GPU 共通 `lookup_unbounded()` が外挿切替閾値を `1.0f / a[0]` (`xm`) ではなく固定 `1.0f` にしており、最右ノード `xm < 1.0` の区間 `[xm, 1.0)` で GPU だけ平坦クランプ→`1.0` で不連続ジャンプ。 | `rgbcurve` または `tonecurve` で最右ノード X を `1.0` 未満へ移動し明部画素を比較。 |
| **P2-33** | Low-Med | `shadhi` | `shadhi.c:462` vs `gaussian.cl:500, 569` | CPU のシャドウループ (`while(shadows2 > 0)`) が `UNBOUND_SHADOWS_L` ではなく `UNBOUND_HIGHLIGHTS_L` を参照。 | `UNBOUND_SHADOWS_L` と `UNBOUND_HIGHLIGHTS_L` の片方のみ立つ v3/v4 移行履歴で `L < 0` or `L > 100` 画素。 |

---

### パターン P3: 確保の無条件化／NULL チェック漏れ／未初期化ポインタ解放

- **[P3-01] [High / 横断パターン — 未初期化ポインタ `free()`]** 3 つの IOP モジュールで同一バグが横展開している:
  - `src/iop/basecurve.c:909, 918-924, 942` (`process_cl_lut`)
  - `src/iop/basicadj.c:1289, 1306-1319, 1367, 1397` (`process_cl`)
  - `src/iop/rgblevels.c:1412, 1439-1509, 1528` (`process_cl`)
  - **仕組み**: `dt_colorspaces_iccprofile_info_cl_t *profile_info_cl;` を未初期化のまま宣言し、`dt_ioppr_build_iccprofile_params_cl()` 到達前のエラーパスで `error:`/`cleanup:` へジャンプ → `dt_ioppr_free_iccprofile_params_cl()` (`src/common/iop_profile.c:1475`) が未初期化スタックポインタに対して `free()` を実行しクラッシュ/ヒープ破壊。
  - **再現条件**: 上記各モジュールの `process_cl` で `dt_ioppr_build_iccprofile_params_cl` より前のバッファ確保/転送が失敗する。
- **P3-02〜P3-13（NULL チェック欠落群 — OOM 時に即 NULL 参照クラッシュ）**:
  - **P3-02** `src/iop/atrous.c:510, 533, 585`: `calloc(max_scale, sizeof(cl_mem))` 未検査（極小 ROI の `max_scale < 0` でも発火）。
  - **P3-03** `src/iop/basecurve.c:688-689, 1083-1084, 1200-1201`: `dev_col`/`dev_comb`/`col`/`comb`/`tmp` 未検査。
  - **P3-04** `src/iop/colorchecker.c:601, 609, 687-693`: `sources`/`patches`/`params` 未検査。
  - **P3-05** `src/iop/colormapping.c:475, 480, 519`: `mapio`/`var_ratio`/`weight_buf` 未検査。
  - **P3-06** `src/iop/hazeremoval.c:716-728`: `_ambient_light_cl` のフル画像サイズ `dt_alloc_aligned` 未検査。
  - **P3-07** `src/iop/lens.cc:1186-1187, 2758-2759, 2859-2860, 2875-2876`: フル画像サイズ確保および OpenCL 定数バッファ 4 個未検査。
  - **P3-08** `src/iop/agx.c:288-289, 2729-2731, 1338-1367, 2766-2794`: `legacy_params`/`init_global` alloc および `pipe_work_profile == NULL` 未検査。
  - **P3-09** `src/iop/sigmoid.c:117-118, 147-148, 843-847, 722-725, 800-804`: `legacy_params`/`init_global` alloc および `pipe_work_profile`/`base_profile` 未検査。
  - **P3-10** `src/iop/soften.c:187-193`: `process_cl` の `malloc(mat_size)` 未検査。
  - **P3-11** `src/imageio/format/tiff.c:84, 98, 111, 356, 451`: `rowdata = malloc(_rowsize)` 未検査、Windows `g_utf8_to_utf16` 未検査、`cmsSaveProfileToMem` 戻り値未検査。
  - **P3-12** `src/imageio/format/webp.c:132, 165, 190, 198`: `WebPMuxNew()` 未検査、`WebPPictureImportRGBX` / `WebPPictureSharpARGBToYUVA` / `cmsSaveProfileToMem` 戻り値無視。
  - **P3-13** `src/imageio/format/jxl.c:151, 160, 282`: `JxlEncoderCreate()` / `JxlEncoderFrameSettingsCreate()` NULL 未検査（`LIBJXL_ASSERT` が `JxlEncoderGetError(NULL)` を呼ぶ）、`JxlEncoderSetColorEncoding` 戻り値無視。

---

### パターン P4: エラー経路のリーク・未処理例外・`CL_SUCCESS` 誤返却

#### **[P4-01] [Critical / SIGSEGV] `format/webp.c`: `g_fopen` 失敗前後の全エラー経路で無条件 `fclose(NULL)` クラッシュ**
- **箇所**: `src/imageio/format/webp.c:121, 225-230, 245`
- **仕組み**: `FILE *out = NULL;` のまま L225 以前（または `g_fopen` 失敗自体）で `goto error;` すると、L245 が `if(out)` なしで `fclose(NULL)` を呼び **SIGSEGV**。
- **再現条件**: 書込み不可／存在しないディレクトリへ WebP 出力する、または 16383px 超の画像を WebP 出力する。

#### **[P4-02] [Critical / Wild Free] `format/webp.c`: 早期エラー時に未初期化スタック構造体 `pic` へ `WebPPictureFree(&pic)`**
- **箇所**: `src/imageio/format/webp.c:123, 139, 153, 172, 178, 183, 240`
- **仕組み**: `WebPPicture pic;` は L183 `WebPPictureInit(&pic)` まで未初期化。L139/153/172/178/183 のいずれかで `goto error;` すると L240 `WebPPictureFree(&pic)` が未初期化ゴミポインタを `free()` する。
- **再現条件**: `plugins/imageio/format/webp/quality` に範囲外値（例: `101`）を設定して WebP 出力する。

#### **[P4-03] [Medium / Memory Leak] `format/jxl.c`: `out_buf = g_try_realloc(out_buf, ...)` による OOM 時の旧バッファリーク＋`fclose` 未検査**
- **箇所**: `src/imageio/format/jxl.c:389-391, 418, 423`
- **仕組み**: `g_try_realloc` が `NULL` を返すと `out_buf` を上書きしてしまい、`end:` の `g_free(out_buf)` が旧バッファ（数十〜数百 MB）を解放できずリークする。L418 `fclose(out_file)` のフラッシュ失敗も未検査。
- **再現条件**: 大容量可逆 JXL 出力中のメモリ逼迫で `g_try_realloc` が `NULL` を返す。

#### **[P4-04] [High / Leak on `longjmp`] `format/png.c`: `setjmp` 後に確保した `row_pointers`・ICC・旧 EXIF バッファのリーク**
- **箇所**: `src/imageio/format/png.c:78-94, 174-179, 269-276, 288-295, 317-336, 344`
- **仕組み**: `row_pointers`（L317）、ICC `buf`（L269）、旧 EXIF `buf`（L288）はいずれも `setjmp(png_jmpbuf(png_ptr))`（L174）後に確保される。`png_write_image`（L334）が `ENOSPC`/`EIO` 等で `png_error()` → `longjmp` を発火させると L174 へ戻り、`fclose` と `png_destroy_write_struct` のみ実行して `row_pointers` 等が確実にリークする（L344 `fclose` 戻り値も未検査）。
- **再現条件**: 空き容量不足のファイルシステムへ PNG を出力し `png_write_image` 中に `ENOSPC` を発生させる。

#### **[P4-05] [Low-Med] `format/tiff.c`: `TIFFWriteDirectory` / `TIFFClose` フラッシュエラーの未検出**
- **箇所**: `src/imageio/format/tiff.c:341, 560, 572`
- **仕組み**: L560 `TIFFWriteDirectory(tif);` の戻り値を無視し、最終ページのフラッシュも `void TIFFClose(tif)` に委ねるため、`ENOSPC` による切り詰め失敗でも `write_image` が成功（`0`）を返し得る。
- **再現条件**: 残り容量ギリギリのディスクへマルチページ/マスク付き TIFF を出力する。

#### **[P4-06] [High / 常時 VRAM リーク] `overexposed.c`: `process_cl` が正常・エラー両経路で `dev_profile_info`/`dev_profile_lut` を毎フレームリーク**
- **箇所**: `src/iop/overexposed.c:343-351, 366-368`
- **仕組み**: L349 `dt_ioppr_build_iccprofile_params_cl()` で GPU 2 オブジェクト＋ホスト 2 バッファを確保しながら、`error:` に `dt_ioppr_free_iccprofile_params_cl()` 呼び出しが一切存在しない（かつ `profile_info_cl` も未初期化）。
- **再現条件**: OpenCL 有効環境でオーバー露出警告を ON にしてダークルーム再描画を繰り返すだけで毎フレームリークする。

#### **[P4-07] [Medium] `retouch.c`: `rt_build_scaled_mask_cl()` での `dev_mask_scaled` リーク**
- **箇所**: `src/iop/retouch.c:4027-4048`
- **仕組み**: L4040 `dt_opencl_write_buffer_to_device` 失敗時に `*p_dev_mask_scaled` へ代入する前に `goto cleanup;` し、`cleanup:` 側も `dev_mask_scaled` を解放しないためリークする。
- **再現条件**: `rt_build_scaled_mask_cl` でバッファ転送が失敗する。

#### **[P4-08] [High / 横断パターン — OpenCL 失敗時の `CL_SUCCESS` 誤返却]** 6 モジュールで同一欠陥が横展開:
- `src/iop/basecurve.c:768, 784, 805, 855`（`gauss_reduce_cl`/`gauss_expand_cl` 失敗時に `err == CL_SUCCESS` のまま `goto error;`）
- `src/iop/colormapping.c:666`（`dt_bilateral_init_cl` 失敗時に `err == CL_SUCCESS` のまま `goto error;`）
- `src/iop/rawoverexposed.c:254, 267, 272, 291, 300, 315, 319`（コピー成功で `err = CL_SUCCESS` 上書き後、6 箇所の NULL 失敗で再設定せず `goto error;`）
- `src/iop/tonecurve.c:329, 335, 338, 341, 345, 349`（プロファイル構築成功で `err = CL_SUCCESS` 上書き後、5 箇所の LUT/係数確保失敗で再設定せず `goto error;`）
- `src/iop/retouch.c:4035, 4312-4323, 4544-4550`（`dev_mask_scaled == NULL`、`dt_heal_init_cl == NULL`、および `mask_display` による直前エラー上書き）
- `src/iop/hazeremoval.c:716-728, 914-915`（`_ambient_light_cl` が転送失敗時にエラーを返さず `A0 = {NAN, NAN, NAN}` のまま全画面 NaN 出力）
- **仕組み**: いずれも失敗時にパイプラインへ `CL_SUCCESS` を返すため CPU フォールバックが発動せず、未書込み・中間状態・NaN 画像がそのまま後段へ流れる。
- **再現条件**: OpenCL VRAM 逼迫下等で該当確保/カーネル呼び出しが失敗する。

#### **[P4-09] [Critical / Process Abort & Leak] `format/exr.cc`: `extern "C"` `write_image` に `try`/`catch` が無く OpenEXR 例外でプロセス強制終了**
- **箇所**: `src/imageio/format/exr.cc:44, 128-400`（特に L145, 170-175, 281, 315, 357, 387, 390）
- **仕組み**: `imageio.c:1507/1515` の C コードから呼ばれる `extern "C"` 関数でありながら、読込側 (`imageio_exr.cc:63-79`) と異なり `try`/`catch` が皆無。`Imf::OutputFile`（L387）や `writePixels`（L390）が例外を送出すると C 境界を越えて `std::terminate()` で即座にプロセス全体が落ち、巻き戻し中も生ポインタ `out_image`・`mask_bufs`・`xmp_string`・`out_mask`・`raster_mask` がすべてリークする。
- **再現条件**: 書込み不可／存在しないディレクトリや満杯ディスクへ OpenEXR 出力する。

#### **[P4-10] [High / Memory Leak] `format/exr.cc`: ラスターマスク失敗時の早期 `return 1;` で `out_image`/`mask_bufs`/`raster_mask` をリーク**
- **箇所**: `src/imageio/format/exr.cc:281, 315, 339-342, 357-362, 380`
- **仕組み**: L342（`!raster_mask`）および L361（`out_mask == NULL`）が直接 `return 1;` するため、16-bit half の `out_image`、既に追加済みの `mask_bufs`、および L361 時は現ループの `raster_mask`（`free_mask == TRUE`）をすべて解放せずリークする。
- **再現条件**: 16-bit half EXR を `export_masks = TRUE` で出力し、2 つ目以降のマスクで `dt_dev_get_raster_mask` が `NULL` を返す（無効モジュール残留マスク）または `out_mask` 確保が失敗する。

#### **[P4-11] [Low / Leak] `format/exr.cc`: 空文字列 `xmp_string` のリーク**
- **箇所**: `src/imageio/format/exr.cc:170-175`
- **仕組み**: `g_free(xmp_string)` が `if(xmp_string && strlen(xmp_string) > 0)` の内側にあるため、空文字列 `""` が返された場合に解放されない。

---

### パターン P5: 32-bit サイズ・インデックス演算のオーバーフロー（閾値別）

> **102MP (`11648×8736 = 101,759,488` px) 判定結論**: `src/iop/`・`src/imageio/`・`src/develop/` 全 223 ファイル中、**102MP 以下で確実に発火する P5 欠陥は 0 件**。最短発火閾値は **119.3 MP**（`j2k.c`）、次いで **134.2 MP**（`tiling.c` OpenCL ROI タイリング・SIGSEGV）。

#### Tier B: 119.3 MP – 536.9 MP（高リスク）

| ID | 発火閾値 | 重大度 | 箇所（`file:line`） | 式と型（左結合 32-bit 溢れ） | 再現条件・影響 |
|---|---:|---|---|---|---|
| **P5-01** | **119.3 MP** | Medium | `src/imageio/format/j2k.c:256, 262, 267, 285, 291, 296` | `(float)(numcomps * w * h * prec)` (`OPJ_UINT32`, `36 * w * h >= 2^32`) | >= 119.3 MP 画像を JPEG 2000 Cinema 2K/4K プリセットで出力 → `tcp_rates` 破損。 |
| **P5-02** | **134.2 MP** | **Critical** | `src/develop/tiling.c:1922, 1923` (`_default_process_tiling_cl_roi`) | `(size_t)(in_dy * ipitch)` / `(size_t)(out_dy * opitch)`（`int in_dy, ipitch = width * 16`、`16 * w * h >= 2^31`） | >= 134.2 MP 画像を OpenCL で ROI タイリングモジュール（`lens`/`ashift`/`liquify` 等）処理 → 負値符号拡張で即 **SIGSEGV**（CPU 版 L1074 は `(size_t)` キャスト済み）。 |
| **P5-03** | 536.9 MP | High | `src/imageio/imageio_jpeg.c:766` | `dt_alloc_align_uint8(4 * jpg.width * jpg.height)` (`int`) | >= 536.9 MP JPEG 読込で負値確保失敗、>= 1.07 GP で正ラップ→**過小確保＆ヒープオーバーフロー**。 |
| **P5-04** | 536.9 MP | High | `src/imageio/imageio.c:678` | `dt_alloc_align_uint8(4 * jpg.width * jpg.height)` (`int`) | >= 536.9 MP 埋込 JPEG サムネイル読込で同様。 |
| **P5-05** | 536.9 MP | High | `src/imageio/imageio.c:955` | `out + ... + sj * j`（`int sj = wd * 4`, `int j`；L899 には `(size_t)` あり） | >= 536.9 MP の回転/反転付き 8-bit 画像読込で **SIGSEGV**。 |
| **P5-06** | 536.9 MP | High | `src/imageio/format/tiff.c:181, 199, 216` (+ L250) | `(size_t)(4 * (y * d->global.width + x))`（全項 `int`、キャスト位置誤り） | >= 536.9 MP で `shortfile`（白黒自動グレースケール）TIFF 出力 → **SIGSEGV**。 |
| **P5-07** | 536.9 MP | High | `src/imageio/format/j2k.c:402` | `in[i * 4 + k]` (`int i, k`) | >= 536.9 MP の 12-bit J2K 出力で負添字 **SIGSEGV**。 |
| **P5-08** | 536.9 MP | High | `src/imageio/imageio_gm.c:148`, `imageio_im.c:144` | `index < img->width * img->height * 4` (`int32_t`) | >= 536.9 MP の CMYK 画像を GM/IM 経由で読込 → 巨大 `size_t` 比較で **SIGSEGV**。 |
| **P5-09** | 536.9 MP | Medium | `src/imageio/imageio_exr.cc:243, 246, 249, 252` | `buf - dx * 4 - dy * img->width * 4 + c` (`int`) | `dataWindow.min.y * width >= 536.9M` の EXR 読込。 |
| **P5-10** | 536.9 MP | Medium | `src/develop/pixelpipe_hb.c:2973` | `for(int k = 0; k < ch * roi_out->width * roi_out->height; k++)` (`int`) | >= 536.9 MP で `-d nan` 有効時。 |
| **P5-11** | 536.9 MP | High | `src/develop/imageop_math.c:73, 82, 133-137, 613, 764, 937` | `bpp * (iw * jj + ...)`, `4 * idx`, `4 * (out_stride * y)` (`int`/`int32_t`) | >= 536.9 MP のズーム/縮小/demosaic 縮小パスで **SIGSEGV**。 |
| **P5-12** | 536.9 MP | Medium | `src/develop/masks/object.c:901, 1621` | `buf + y * stride`（`int y, stride = 4 * w`；直前 `g_try_malloc0` は `(size_t)` 済） | >= 536.9 MP のオブジェクトマスク描画。 |
| **P5-13** | 536.9 MP | Medium | `src/iop/defringe.c:120` | `width * height * channels * sizeof(float)`（左結合 `int` 溢れ後に `* sizeof(float)`） | >= 536.9 MP で `basebuffer` が巨大化し `tiling->factor` が破綻（タイリング無効化）。 |
| **P5-14** | 536.9 MP | High | `src/iop/demosaic.c:837, 885` | `in + width * first_in * ch`, `out + group * width * 4` (`int`) | >= 536.9 MP の CPU demosaic タイリングで負オフセット **SIGSEGV**。 |
| **P5-15**〜**P5-19** | 536.9 MP | High | `demosaicing/amaze.cc:1216..1332`, `lmmse.c:553`, `rcd.c:375`, `vng.c:56..315`, `xtrans.c:507,1619` | `out[(row * width + col) * 4]` 等 (`int`) | >= 536.9 MP の各 CPU demosaic アルゴリズム（非タイリングまたは大タイル）。 |
| **P5-20**〜**P5-27** | 536.9 MP | High | `primaries.c:141`, `lens.cc:2770,2793`, `retouch.c:3130,3337-3398`, `watermark.c:1075-1079`, `dither.c:422-437`, `basicadj.c:800`, `colormapping.c:182`, `rgblevels.c:1205,1312,1347` | `4 * width * height`、`const size_t idx = 4 * (y * width + x)`、`int k < 4U*npixels` 等 | >= 536.9 MP の各 IOP CPU 処理で負値符号拡張／カウンタ溢れ **SIGSEGV**。 |
| **P5-28** | 536.9 MP | Medium | `levels.c:412`, `monochrome.c:212,243`, `rgbcurve.c:1900`, `tonecurve.c:410`, `splittoning.c:163,172`, `vibrance.c:112,115` | `for(int k = 0; k < 4 * npixels; k += 4)`（カウンタ `int` 溢れ） | >= 536.9 MP の各 IOP CPU 処理で UB / 早期終了 / OOB。 |

#### Tier C: > 537 MP – 4.29 GP（潜在欠陥）

- **715.8 MP (`signed int` `3*w*h`)**:
  - **P5-29** `src/imageio/format/pdf.c:333`: `dt_alloc_align_type(uint16_t, 3 * data->width * data->height)`（L319 の 8-bit 枝には `(size_t)3` があるが 16-bit 枝 L333 に欠落）。
  - **P5-30** `src/iop/colortransfer.c:132, 250, 251`（非推奨モジュール）。
- **1.07 GP – 1.43 GP (`uint32_t` `4*w*h` / `3*w*h`)**:
  - **P5-31** [High] `src/imageio/format/jxl.c:344, 354, 355`: `uint32_t width, height` に対し L354 `4 * ((y * width) + x)` が **1.07 GP** でラップ（誤画素読出し）、L344 `width * height * 3 * sizeof(float)` が **1.43 GP** で `uint32_t` 溢れ後に `* sizeof(float)` され **過小 `g_try_malloc` → ヒープバッファオーバーフロー**。
  - **P5-32** `src/develop/imageop_math.c:72`: `bpp * wd * j` (`uint32_t`) が 1.07 GP でラップ。
- **2.15 GP (`signed int` `w*h`) / 4.29 GP (`unsigned int` `w*h`)**（`P5-C3`）:
  - `src/develop/`: `pixelpipe_hb.c:1908,2937,3321`、`blend.c:880,1481,1502`、`masks/{circle.c,detail.c,gradient.c,group.c,object.c}`
  - `src/imageio/`: `imageio_dng.c:900` (`int k = fwrite(...)`)
  - `src/iop/`: `blurs.c:479`、`lens.cc:1983`、`rawprepare.c:347,370`、`liquify.c:1101,1291`、`highlights.c:444`、`hlreconstruct/{opposed.c:359,segbased.c:478,749,segmentation.c:97..500}`、`toneequal.c:815`、`cacorrect.c:332..1181`、`demosaicing/{amaze.cc,basics.c,capture.c,lmmse.c,rcd.c,vng.c,xtrans.c}`、`rawdenoise.c:346-347`、`scalepixels.c:175`、`equalizer_eaw.h:40`、`clahe.c:159`、`colortransfer.c:224`、`ashift_lsd.c:403..2161`（4.29 GP）。

---

### パターン P6: 定数真・死コード・不要処理

- **[P6-01] [Low]** `src/iop/overexposed.c:343`: L333–341 で `work_profile == NULL` なら `goto error;` しているため `const int use_work_profile = (work_profile == NULL) ? 0 : 1;` は定数 `1`。
- **[P6-02] [Low]** `src/iop/agx.c:1359, 1369-1371, 983-989`: `process()` で `rendering_profile.matrix_in` の転置と `nonlinearlut = FALSE` を計算するが一切未使用（参照されるのは `matrix_in_transposed` のみ）。また `for(i = 0; i < 3; i++)` 内でスカラー `master_outset_ratio`/`master_unrotation_ratio` を毎回 `1.f` に再代入。
- **[P6-03] [Low]** `src/iop/sigmoid.c:800-830`: `DT_SIGMOID_METHOD_RGB_RATIO` モードではカーネルが色変換行列を一切使わないにもかかわらず、毎回 `_calculate_adjusted_primaries()` と 3 回の `dt_opencl_copy_host_to_device_constant()` を実行。

---

### Part E 確定バグ（キャッシュ整合性 & XMP 読込堅牢性）

#### **[E-01] [Critical / Stale Mipmap Race & 永続ディスク汚染] `mipmap_cache.c`: ロック競合時にメモリキャッシュ無効化をスキップ**
- **箇所**: `src/common/mipmap_cache.c:1287-1312, 624-688`, `src/common/cache.c:81-104`, `src/views/darkroom.c:1213-1218, 3676-3681`
- **仕組み**: `dt_mipmap_cache_remove_at_size()`（L1295）がノンブロッキングの `dt_cache_testget(..., 'w')`（`trywrlock`）を呼ぶため、他スレッドが read/write ロック保持中だと **メモリ上に存在しても `NULL` を返す**。コードはこれを「メモリ不在」と誤認して `else` 分岐へ進み、ディスク上の `.jpg` だけを `unlink` してメモリ上の古いエントリを `INVALIDATE` も `dt_cache_remove()` もしない。直後に呼出し側が `dt_history_hash_set_mipmap(imgid)` で DB ハッシュを最新化するため同期済みと誤認され、さらに後日その古いメモリエントリが LRU 退避／終了する際、`_mipmap_cache_deallocate_dynamic()`（L624-688）が `INVALIDATE` 未設定かつディスク不在を見て **古いサムネイルをディスクへ再書き出し**し、再起動後も古いサムネイルが永続化する。
- **再現条件**: フィルムストリップ表示／バックグラウンドサムネイル生成と並行してダークルームで編集後に画像切替または終了し、`dt_mipmap_cache_remove(imgid)` と他スレッドの `dt_mipmap_cache_get(imgid, mip, ...)` のロックが競合する。

#### **[E-02] [Medium / Lock Leak] `mipmap_cache.c`: `_init_f()` の `DT_MIPMAP_FULL` ロード失敗時に read ロックを永久リーク**
- **箇所**: `src/common/mipmap_cache.c:1159-1161, 1366, 1387-1403`
- **仕組み**: `DT_MIPMAP_FULL` 読み込み失敗時、`dt_mipmap_cache_get` は `buf.buf = NULL` かつ **read ロック保持のまま**返却する（L1159-1161）。`_init_f()` は `if(!buf.buf)` の早期 return で `dt_mipmap_cache_release(&buf)` を呼ばないため read ロックが永久リークし、後の `dt_cache_remove()`/`dt_cache_gc()` の `trywrlock` ループをハングさせ得る。
- **再現条件**: 破損・読込不能な画像ファイルに対して `DT_MIPMAP_F` を生成する（例: ダークルームで開く）。

#### **[E-03] [Critical / 既存 DB 履歴の無警告ワイプ] `exif.cc`: `params` blob を欠く履歴エントリによる全履歴破棄＋DB 破壊（**確定バグ**）**
- **箇所**: `src/common/exif.cc:3671-3678, 3720-3735, 4257-4284, 4578-4584, 4627, 4643-4645, 4701`
- **判定**: 単なる防御的設計ではなく **確定バグ**。
- **仕組み**:
  1. `_read_history_v2()`（L3720-3732）は、全エントリ中 **1 件でも** `!(entry->have_operation && entry->have_params && entry->have_modversion)` があると `g_list_free_full(history_entries, ...)` で全履歴を破棄し `NULL` を返す（ログは `DT_DEBUG_IMAGEIO` のみ）。
     - 注: darktable 自身が書き出した 0 バイト params は属性 `darktable:params=""`（または `"gz01..."`）が残るため `have_params = TRUE` となり発火しないが、手動編集・外部ツールによる空属性除去・破損で **`darktable:params` 属性が欠落した場合** に確実に発火する。
  2. **決定的欠陥**: 呼出し元 `dt_exif_xmp_read()`（L4257）は「パースエラーによる `NULL`」と「履歴 0 件」を区別しない。そのまま SQLite トランザクションを開始して **`DELETE FROM main.history WHERE imgid = ?1`（L4271-4284）を実行**し、0 件 INSERT・`history_end = 0` 書込み・`DT_IMAGE_AUTO_PRESETS_APPLIED` クリア・**COMMIT（L4643-4645）** を行い、**成功を意味する `FALSE`（L4701）を返却**する。
  3. 結果として、壊れた XMP を拒否して既存履歴を守るどころか、**呼出し元（`dt_history_load_and_apply` / 起動時クローラ / CLI）に成功と誤認させたまま既存 DB 履歴を無警告で全消去**する。加えて L3671-3678 は `dt_exif_xmp_decode()` の成否に関わらず `have_params = TRUE` を立てるため、不正データ `darktable:params="ZZZZ"`（デコード結果 `NULL`）は素通りして `op_params = NULL` を DB 登録する不整合もある。
- **再現条件**: 任意の複数モジュール履歴を持つ `.xmp`（`xmp_version="5"`）から 1 エントリの `darktable:params="..."` 属性のみを削除し、「サイドカーファイルを読み込む」（`dt_exif_xmp_read`）または変更 XMP 再読込を実行する → エラー通知なしで当該画像の `main.history` が全削除され `history_end = 0` になる。

#### **[E-04] [Medium] `exif.cc` 同一経路の付随確定バグ 4 件**
- `src/common/exif.cc:3526-3543, 3573-3575`: `_read_history_v1()` で `enabled_iter`/`modversion_iter`/`params_iter` の `!= end()` チェック欠落（要素数不足の v1 XMP で終端イテレータ参照 UB/クラッシュ）。
- `src/common/exif.cc:3696`: `string str = g_strdup(value_item.c_str());` が `g_strdup` 戻り値を解放せず毎回メモリリーク。
- `src/common/exif.cc:4469`: `xmp_version < 3 && !base_order` の早期 `return TRUE;` で L4269 開始済みの SQLite トランザクションをロールバックせず終了。
- `src/common/exif.cc:3234-3242`: `dt_exif_xmp_decode()` で `"gz"` や `"gz1"`（長さ < 4）の入力に対し `input[2]`/`input[3]`・`strdup(input + 4)` が終端 NUL 超え OOB 読出し。

*(軽微注記 `E-00`: `src/develop/pixelpipe_cache.c:469` の `cache->data` は `cache->data[k]` の誤記だが `_free_cacheline()` が `NULL` を安全に処理するため実害なし。)*

---

## 3. 未確定所見（仮説・要実機／外部ヘッダ確認）

| ID | 箇所 | 未確定の内容と確認手順 |
|---|---|---|
| **U-01** | `data/kernels/agx.cl:99, 109, 114, 198` | `__FAST_RELAXED_MATH__ == 1` 時に `dtcl_pow()` が `native_powr(A, B)` へ展開される（`common.h:66`）。`0.0f` 入力時の `native_powr(0.0f, y)` 挙動はドライバ依存で NaN 化し得るが未実測。 |
| **U-02** | `src/imageio/format/j2k.c:256..296` | OpenJPEG 2.x の `OPJ_UINT32` 前提で 119.3 MP（P5-01）だが、システムヘッダ未参照のため、万一いずれかが符号付き `int` のビルドなら **59.7 MP（102MP で発火）** へ低下する。ビルド環境の `openjpeg.h` で要確認。 |
| **U-03** | `src/iop/colorreconstruction.c:286, 324, 360, 818` | バイラテラルグリッド積 `b->size_x * b->size_y * b->size_z` は通常縮小グリッドだが、極小 `sigma_s`/`sigma_r`＋超大画像で 32-bit 溢れするか未検証。 |
| **U-04** | `src/iop/demosaicing/capture.c:693-695` vs `capture.cl:208-210` (+ `xtrans.c:1661`) | `true_monochrome` (`filters == 0`) で CPU は `CAPTURE_CFACLIP`、GPU は `whites[0]`（`temperature.enabled` 時に WB 係数乗算）を参照。`true_monochrome` で `temperature.enabled` が真になる条件は未確認（付記: `xtrans.c:1661` `process_vng_cl` 戻り値未検査）。 |
| **U-05** | `src/iop/globaltonemap.c:292 vs 488`, `monochrome.c:219 vs 270` | バイラテラル `scale` の `fmaxf(..., 1.f)` が GPU 側に欠落（`P2-19` 同型）。現行パイプラインで両モジュールに `roi_in->scale > piece->iscale` が到達し得るか未確認。 |
| **U-06** | `src/iop/graduatednd.c:895-896` vs `extended.cl:44, 69` | `mask_display` 時に CPU は alpha を復元するが GPU は `pixel.w /= dens` のみ。blendop パスとの実機相互作用は未確認。 |
| **U-07** | `src/iop/lut3d.c:1042` | `sizeof(float) * 3 * level^3 + 1`（括弧欠落で +4B ではなく +1B）。`lut3d.cl` 最大添字は `3*level^3 - 1` で実害なし確認済み。 |
| **U-08** | `src/imageio/format/exr.cc:214-222` | 不正カスタム ICC で XYZ 和が `0` のとき chromaticities がゼロ除算で `NaN` になり得る。 |
| **U-09** | `src/imageio/format/jxl.c:223, 413-416` | `pipe` の NULL ガード欠落（現状 `x-copy` 以外では非 NULL）および `runner` 先行破棄（現 libjxl では無害だが `encoder` 先行破棄が安全）。 |

---

## 4. 次フェーズ向け修正優先度候補（実装未実施・提案のみ）

1. **最優先（クラッシュ・メモリ破壊・データ消失 — Critical）**:
   - `P2-01` (`hlreconstruct/laplacian.c:832-856` 1/16 `temp` OOB/破損)
   - `P2-02` (`agx.c:2752` `cl_mem`→CPU 関数クラッシュ) / `P2-03` (`sigmoid.c` `colors!=4` OOB)
   - `P4-01`・`P4-02` (`format/webp.c` `fclose(NULL)`・未初期化 `WebPPictureFree`)
   - `P4-09` (`format/exr.cc` `extern "C"` 内 `try/catch` 欠如による強制終了)
   - `P1-01` (`format/tiff.c:447` マルチマスク `rowdata` 縮小ヒープ破壊)
   - `P5-02` (`develop/tiling.c:1922` 134.2MP OpenCL ROI タイリング SIGSEGV)
   - `E-03` (`common/exif.cc:3723/4257` 破損 XMP による DB 履歴無警告ワイプ)
   - `E-01` (`common/mipmap_cache.c:1295` ロック競合時の永続サムネイル汚染)
2. **高優先（通常設定での CPU/GPU 出力乖離・常時リーク・横断欠陥 — High）**:
   - `P2-04` (`vignette` 既定設定 10.4% 乖離)、`P2-05` (`levels` 100 倍乖離)、`P2-06` (`colorreconstruction.cl:156` `=` 上書き)、`P2-07` (`liquify` `+0.5f`)、`P2-09` (`overexposed` 輝度)、`P2-10` (`rawoverexposed` `CLARG(color)`)、`P2-11`/`P2-12` (`demosaic`)、`P2-13` (`highlights` Linear RAW)、`P2-28` (`invert` 4-Bayer OOB)、`P2-32` (`rgbcurve`/`tonecurve` `lookup_unbounded`)
   - `P3-01`（3 モジュール横断: 未初期化 `profile_info_cl` `free`）、`P4-06` (`overexposed` 毎フレーム VRAM リーク)、`P4-08`（6 モジュール横断: `CL_SUCCESS` 誤返却）、`P4-04`/`P4-10`（PNG/EXR リーク）
3. **中優先（大画像・エッジケース堅牢化）**:
   - `P5-01`, `P5-03`〜`P5-31`（119MP–1.43GP 32-bit オーバーフロー群の一括 `size_t` 化）、残りの `P2-14`〜`P2-33`、`P3-02`〜`P3-13`、`E-02`/`E-04`/`P1-02`〜`P1-04`。
