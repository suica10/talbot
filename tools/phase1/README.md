# TALBOT Phase 1 実測ツールキット (`tools/phase1/`)

darktable 5.6.2 のボトルネック実測（OpenCL ON vs OFF 比較、モジュール別時間・`--bench-module`・タイル分割・ピーク RSS・カタログ規模スケーリング）を、darktable 標準内蔵機能のみで再現性高く実行するためのツール群です。

---

## 1. 入力 CSV の形式 (`pairs.csv`)

`raw,xmp` の 2 列を持つ UTF-8 CSV を用意します（`xmp` が空欄の場合は darktable 既定スタックで現像されます）。テンプレートとして `pairs.example.csv` を同梱しています。

```csv
raw,xmp
D:\bench-raw\sony_a7rv_61mp.ARW,D:\bench-raw\sony_a7rv_61mp.ARW.xmp
D:\bench-raw\canon_r5_45mp.CR3,D:\bench-raw\canon_r5_45mp.CR3.xmp
```

---

## 2. デスクトップ（RTX 3080）での実行手順

### 2.1 一括ベンチマーク実行 (`run_bench.ps1`)
同一の `ConfigDir`（`darktablerc`）・同一 RAW・同一 XMP を使って、**OpenCL ON (`--conf opencl=TRUE`) と OFF (`--conf opencl=FALSE`) の両方**で全通し（`-d perf -d opencl -d tiling`）および `--bench-module`（50 回反復）を実行します。

```powershell
cd tools\phase1
powershell -ExecutionPolicy Bypass -File .\run_bench.ps1 `
  -PairsCsv .\pairs.csv `
  -DarktableCli "C:\msys64\opt\darktable\bin\darktable-cli.exe"
```

主なオプション：
- `-Modules`: `--bench-module` 対象モジュール配列（既定: `demosaic`, `diffuse`, `denoiseprofile`, `filmicrgb`, `agx`, `colorbalancergb`, `lens`, `exposure`）
- `-ConfigDir`: 既存の `darktablerc` を流用したい場合に指定（未指定時は `tools/phase1/bench-config` を自動作成し ON/OFF で共有）
- `-SkipBenchModule`: 全通し（`-d perf`）のみ回したい場合に指定

生ログは上書きされず `perf-logs/<yyyyMMdd_HHmmss>/` に保存され、終了時に `parse_perf.py` が自動実行されて `scores.csv` へ追記されます。

### 2.2 ログの単独再パース (`parse_perf.py`)
```powershell
python parse_perf.py --logs .\perf-logs\20261208_150000 --csv .\scores.csv
```

### 2.3 合成カタログ生成 (`make_catalog.py`)
ライブラリ DB / サムネイル等のスケーリング計測向けに、種 RAW を指定枚数（`500` / `2000` / `10000`）まで専用フォルダへ複製・改名します（元フォルダは一切変更しません）。

```powershell
python make_catalog.py --src D:\bench-raw\seeds --dst D:\bench-catalog-2000 --count 2000 --include-xmp
```
（※ 同一ドライブ上でディスク容量を節約したい場合は `--hardlink` を追加可能）

---

## 3. 出力の読み方 (`scores.csv`)

| 列名 | 意味 |
| :--- | :--- |
| `file` | 入力ファイル名 |
| `module` | IOP モジュール名、`TOTAL_PIXELPIPE`（全通しパイプライン合計）、または `bench:<mod>`（`--bench-module` の 1 回あたり相当秒数） |
| `opencl` | 実際の実行経路：<br>• `ON_GPU`: OpenCL ON で実際に GPU 実行<br>• `ON_FALLBACK_CPU`: **OpenCL ON 指定だったが自動無効化／CPU フォールバック発生（要注意）**<br>• `ON_MIXED`: 一部モジュールのみ GPU、一部が CPU<br>• `OFF`: OpenCL OFF 指定で CPU 実行 |
| `seconds` | 処理時間（秒） |
| `tiling_tiles` | `-d tiling` で検出されたタイル分割数（発生なしは `0`） |
| `peak_rss_mb` | `darktable-cli` プロセスのピークワーキングセット（MB） |

> **OpenCL 自動無効化の検出について**: darktable 5.6 は OpenCL が CPU より遅いと判断したデバイスやドライバ不具合時に自動で OpenCL を無効化します。`run_bench.ps1` は生ログ内の `[opencl_init]` および各モジュールの `on GPU` / `on CPU` を照合し、意図しない CPU フォールバックを `ON_FALLBACK_CPU` として警告・記録します。
