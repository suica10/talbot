# TALBOT ビルド検証記録（BUILD-NOTES）

- 作成日: 2026-12-08
- リポジトリ: `https://github.com/suica10/talbot`
- ベースタグ / 作業ブランチ: `release-5.6.2` → `talbot/5.6.2-base`
- ビルド結果: **成功（ソースコード変更なし）**

---

## 1. 実行環境

| 項目 | バージョン / 詳細 |
| :--- | :--- |
| OS | Microsoft Windows 11 Pro for Workstations (10.0.26300, 64-bit) |
| 物理メモリ | 16,231 MB（darktable 起動ログ計測値） |
| GPU | NVIDIA Quadro P400 (VRAM 2,048 MB / Driver 582.53 / OpenCL 3.0 CUDA) |
| ビルド環境 | MSYS2 (Installer `20260927`, `UCRT64` サブシステム) |
| コンパイラ | GCC 16.2.0 (`gcc.exe (Rev7, Built by MSYS2 project) 16.2.0`) |
| ビルドツール | CMake 4.5.1 / Ninja 1.13.2 / OpenMP 5.2 |
| 主要依存ライブラリ | GTK3, SQLite 3.54.1, Exiv2 0.28.9, Lensfun 0.3.4, Lua 5.4.9 (API 9.7.0), LibRaw 0.22.0 (intree), Pugixml 1.16, OpenEXR 3.5.5, libjxl, libavif, libheif 1.23.7, libwebp 1.6.0, libpng 1.6.59, libtiff 4.7.2, CURL 8.23.0, ICU 78.3, GMIC, GraphicsMagick 1.3.50, gPhoto2, OSMGpsMap 1.2.2, SDL2, PortMidi |
| AI ランタイム | ONNX Runtime DirectML 1.24.4（`microsoft.ml.onnxruntime.directml.1.24.4.nupkg`、CMake 構成時に NuGet から SHA512 検証付きで自動取得） |

---

## 2. ビルド手順の実記録

上流公式ドキュメント `packaging/windows/README.md` に従い、以下の手順で実施した。

### 2.1 リポジトリ取得・ブランチ作成

```powershell
git clone --recurse-submodules https://github.com/suica10/talbot C:\Users\user\.gemini\antigravity\scratch\talbot
git -C C:\Users\user\.gemini\antigravity\scratch\talbot checkout -b talbot/5.6.2-base release-5.6.2
git -C C:\Users\user\.gemini\antigravity\scratch\talbot submodule update --init src/external/LibRaw src/external/OpenCL src/external/libxcf src/external/lua-scripts src/external/rawspeed src/external/whereami
```

※ `src/tests/integration`（`darktable-tests.git`）はテスト用 RAW 画像群が巨大で 20 分以上完了しなかったため中断し、ビルド必須の `src/external/*` 6 サブモジュールのみ `release-5.6.2` のコミットへチェックアウトした（後述のエラー記録参照）。

### 2.2 MSYS2 導入・パッケージ更新・依存導入

```powershell
winget install --id MSYS2.MSYS2 -e --accept-source-agreements --accept-package-agreements
```

MSYS2 ベース更新（2 回実行）：

```bash
pacman -Syu --noconfirm
pacman -Syu --noconfirm
```

`packaging/windows/README.md` 指定のツールチェーンおよび依存パッケージ一式（計 284 パッケージ、ダウンロード約 646 MiB）を導入：

```bash
pacman -S --needed --noconfirm base-devel git intltool po4a \
  mingw-w64-ucrt-x86_64-{cc,cmake,gcc-libs,ninja,omp,libxslt,curl,drmingw,exiv2,gettext,gmic,graphicsmagick,gtk3,icu,imath,iso-codes,lcms2,lensfun,libavif,libarchive,libgphoto2,libheif,libjpeg-turbo,libjxl,libpng,libraw,librsvg,libsecret,libtiff,libwebp,libxml2,lua54,opencv,openexr,openjpeg2,osm-gps-map,portmidi,potrace,pugixml,SDL2,sqlite3,webp-pixbuf-loader,zlib}
```

### 2.3 CMake 構成（Release + AI 有効）

`DefineOptions.cmake` では `USE_AI` の既定値が `OFF` のため、5.6 の AI 基盤（ONNX Runtime DirectML）を含めるため `-DUSE_AI=ON` を明示指定した。また MSYS2 CMake の `file(DOWNLOAD)` が NuGet API へ TLS 接続できるよう CA バンドル環境変数を指定した。

```bash
# UCRT64 環境で実行
export SSL_CERT_FILE=/ucrt64/etc/ssl/certs/ca-bundle.crt
export CURL_CA_BUNDLE=/ucrt64/etc/ssl/certs/ca-bundle.crt
cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/opt/darktable -DUSE_AI=ON -S . -B build
```

### 2.4 Release ビルド・インストール

```bash
cmake --build build
cmake --install build
```

- インストール先: `C:\msys64\opt\darktable`（実行ファイル: `C:\msys64\opt\darktable\bin\darktable.exe`, `darktable-cli.exe`）
- **コード変更**: なし（ビルド通過のためのソース修正は一切不要だった）。

---

## 3. 所要時間

| 工程 | 所要時間（実測） |
| :--- | :--- |
| CMake 構成（ONNX Runtime DirectML 1.24.4 の NuGet 取得＋SHA512 検証込み） | `0m20.3s`（初回サブモジュール・オプション確認前のフル検査時は `0m57.2s`） |
| Release ビルド（全 972 ターゲット）＋ インストール（`/opt/darktable`） | **`11m33.7s`** |

---

## 4. 発生したエラーとその解決

1. **`src/tests/integration` サブモジュールのクローン遅延**
   - 現象: `git clone --recurse-submodules` で本体（約 1.42 GB）と `src/external/*` 取得後、`darktable-tests.git` の取得が 22 分経過しても完了しなかった。
   - 解決: ビルドには不要のためクローンを中断し、`release-5.6.2` へチェックアウト後にビルド必須 6 サブモジュール（`LibRaw`, `OpenCL`, `libxcf`, `lua-scripts`, `rawspeed`, `whereami`）のみ `git submodule update --init` で展開した。
2. **`pacman` ダウンロード時のミラー 429 / タイムアウト**
   - 現象: `mirror.msys2.org` から HTTP 429・速度低下エラーで数パッケージのみ取得失敗。
   - 解決: 同一の `pacman -S --needed --noconfirm ...` を再実行し、キャッシュ済みを再利用して残り 23.76 MiB を取得・導入完了。
3. **初回 CMake 構成時の `src/external/libxcf` 未展開エラー**
   - 現象: `src/external/libxcf does not contain a CMakeLists.txt file.`
   - 解決: `git submodule update --init --force src/external/libxcf` を実行して解決。
4. **`USE_AI` の既定値が `OFF`**
   - 現象: オプション無指定の CMake 構成では `-- AI features: disabled` となった。
   - 解決: `DefineOptions.cmake`（L26: `option(USE_AI "Enable AI support" OFF)`）を確認し、`-DUSE_AI=ON` を明示して再構成。
5. **ONNX Runtime DirectML の NuGet ハッシュ取得失敗**
   - 現象: `Could not obtain integrity hash for microsoft.ml.onnxruntime.directml.1.24.4.nupkg from package repository.`
   - 原因: MSYS2 環境の CMake `file(DOWNLOAD)` が既定で CA 証明書を参照できていなかった（`curl` 単体では HTTP 200 を確認）。
   - 解決: `SSL_CERT_FILE=/ucrt64/etc/ssl/certs/ca-bundle.crt` と `CURL_CA_BUNDLE` を設定して CMake を再実行したところ、NuGet から SHA512 ハッシュ取得・検証および `microsoft.ml.onnxruntime.directml.1.24.4.nupkg` の展開まで自動完了した。

### 未解決のまま残った問題・留意点

- **`lensfun-update-data` の失敗**: 平文 HTTP（`http://lensfun.sourceforge.net/...`, `http://wilson.bronger.org/...`）接続が `WinError 10013` で拒否された。MSYS2 の `mingw-w64-ucrt-x86_64-lensfun` 同梱データベース（`C:/msys64/ucrt64/share/lensfun/version_1`）がビルド時にインストールされたためビルド・実行への支障はない。
- **バージョン文字列の `+dirty`**: 未コミットファイル（`RENAME-PLAN.md` 等）存在下でビルドしたため `5.6.2+dirty` と表示された（機能影響なし）。
- **`src/tests/integration` 未取得**: 統合テストを実行するフェーズで必要になった場合、`--depth 1` 等で別途取得が必要。

---

## 5. 動作確認結果（Task A-3）

| 項目 | 結果 | 確認内容 |
| :--- | :--- | :--- |
| GUI 起動 | **OK** | `darktable.exe --configdir <tmp> --cachedir <tmp> --conf plugins/ai/enabled=TRUE -d ai` が正常起動（プロセス生存・ウィンドウハンドル生成確認、stderr エラー 0 件）。バージョン表示 `darktable 5.6.2+dirty [windows]`。 |
| `darktable-cli --version` | **OK** | `darktable 5.6.2+dirty` を正常応答。 |
| `darktable-cli --bench-module` | **OK** | `--bench-module` は `--core` 以降のコアオプションとして実装されている（`src/common/darktable.c`）。`darktable-cli.exe <jpg> <xmp> <out> --core --bench-module exposure -d perf` で正常実行：`[bench module export GPU] 'exposure' takes 0.00006s, 0.15mpix, 2559.750pix/us`。 |
| AI 基盤（ONNX Runtime） | **OK** | Compile options に `AI -> ENABLED`、`install/bin` に `onnxruntime.dll`（17.3 MB）と `onnxruntime_providers_shared.dll` を確認。既定設定 `plugins/ai/enabled=FALSE` では `[darktable_ai] AI subsystem is disabled` だが、`--conf plugins/ai/enabled=TRUE -d ai` で `ai_models.json` から 5 モデル（`mask-object-sam21-small`, `mask-object-segnext-b2hq`, `denoise-nind`, `rawdenoise-nind`, `upscale-realplksr`）のレジストリ読み込みを確認。 |

---

## 6. Phase 1 調査準備の確認結果（Task C）

ローカル同梱のサンプル JPEG（`/opt/darktable/share/darktable/style/image-1.jpg`、外部送信なし）と最小ダミー XMP を用いて計測経路と OpenCL 認識を確認した。

### 6.1 `-d perf` 計測経路

実行コマンド形式：

```bash
/opt/darktable/bin/darktable-cli.exe <input> <xmp> <out> --core --configdir <tmp_cfg> --cachedir <tmp_cache> -d perf -d opencl
```

結果: **正常動作（JPEG エクスポート完了、モジュール別処理時間および OpenCL プロファイリング出力を確認）**

抜粋ログ：
```text
[dt_dev_load_raw] loading the image. took 0.006 secs (0.000 CPU)
[export] creating pixelpipe took 0.071 secs (0.062 CPU)
[dev_pixelpipe] took 0.008 secs (0.016 CPU) [export] processed `colorin' on GPU
[dev_pixelpipe] took 0.005 secs (0.000 CPU) [export] processed `finalscale' on GPU
[dev_pixelpipe] took 0.005 secs (0.000 CPU) [export] processed `colorout' on GPU
[opencl_profiling] profiling device 0 ('NVIDIA CUDA Quadro P400'):
[opencl_profiling] spent  0.0027 seconds totally in command queue (with 0 events missing)
[dev_process_export] pixel pipeline processing took 0.019 secs (0.016 CPU)
[export_job] exported to `C:/msys64/tmp/dt-verify/out_perf.jpg'
```

※ `--bench-module <module>` を使う場合も `--core --bench-module <module> -d perf` の形式で併用可能であることを確認済み。

### 6.2 `-d opencl` デバイス認識状況

- 認識デバイス: **`NVIDIA CUDA Quadro P400`**（Device 0）
- プラットフォーム / ベンダー: `NVIDIA CUDA` / `NVIDIA Corporation`
- ドライバ / OpenCL 版本: Driver `582.53` / `OpenCL 3.0 CUDA API=300`
- VRAM / 演算ユニット: Global Mem `2048 MB` / Max Image Alloc `512 MB` / Compute Units `2`
- ステータス: `[opencl_init] FINALLY: opencl PREFERENCE=YES is AVAILABLE and ENABLED`（全 6 OpenCL イベント正常完了・エラー 0）
