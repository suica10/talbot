# REPORT-006: Phase 1 実測ツールキット

- 作成日: 2026-12-08
- ブランチ: `talbot/phase1-toolkit`（ベース: `talbot/5.6.2-base`）
- 種別: 計測ツールキットの作成・一巡検証（本実測なし、darktable 本体コード変更なし）

---

## 1. 成果物一覧（`tools/phase1/` 配下）

| ファイル | 役割 |
| :--- | :--- |
| `tools/phase1/run_bench.ps1` | Windows / PowerShell 用一括ベンチ実行スクリプト。CSV 入力（`raw,xmp`）を受け取り、同一 `ConfigDir`（`darktablerc`）・同一 `CacheDir` で **OpenCL ON (`--conf opencl=TRUE`) と OFF (`--conf opencl=FALSE`) の両方**について、全通し（`-d perf -d opencl -d tiling`）および重点モジュール群の `--bench-module`（既定: `demosaic`, `diffuse`, `denoiseprofile`, `filmicrgb`, `agx`, `colorbalancergb`, `lens`, `exposure`）を実行。日時フォルダ `perf-logs/<timestamp>/` に生ログを上書きせず保存し、`-d opencl` と各モジュールの `on GPU`/`on CPU` から自動無効化・CPU フォールバック（`ON_FALLBACK_CPU`）を検出。実行中プロセスの `PeakWorkingSet64`（MB）を `# TALBOT_META` として生ログへ記録し、終了時に `parse_perf.py` を自動呼び出し。 |
| `tools/phase1/parse_perf.py` | 生ログ（単体ファイルまたは `perf-logs/` 再帰）からモジュール別秒数、`TOTAL_PIXELPIPE`、`bench:<mod>`、タイル分割数（`-d tiling` の `XxY tiles`）、実際の OpenCL 経路、ピーク RSS を抽出し、`scores.csv`（列：`file,module,opencl,seconds,tiling_tiles,peak_rss_mb`）へ追記。 |
| `tools/phase1/make_catalog.py` | 指定フォルダの種 RAW を指定枚数（`500` / `2000` / `10000` 等）まで専用フォルダへ複製・改名（`cat_00001_<stem><ext>`、`--include-xmp` / `--hardlink` 対応）。元ファイルは一切変更しない。 |
| `tools/phase1/pairs.example.csv` | 入力 CSV（`raw,xmp`）のテンプレート。 |
| `tools/phase1/README.md` | デスクトップ（RTX 3080）での実行手順、入力 CSV 形式、`scores.csv` 各列と `ON_FALLBACK_CPU` 判定の読み方を記載。 |
| `tools/phase1/.gitignore` | `perf-logs/`, `scores.csv`, `outputs/`, `*.tmp` 等を Git 管理対象外に指定。 |

---

## 2. 一巡検証の結果（検証環境: #001 ビルド済み `darktable-cli.exe` / Quadro P400 2GB）

リポジトリ同梱サンプル JPEG（`share/darktable/style/image-1.jpg`、外部送信なし）＋ダミー XMP（`exposure` 有効）を用いて一巡検証を実施した。

- **CLI `--help` 確認**: `parse_perf.py --help`、`make_catalog.py --help` ともに正常応答（ExitCode 0）。
- **`make_catalog.py` 確認**: `--count 5 --include-xmp` で専用フォルダへ 5 枚＋XMP の複製・改名（`cat_00001_sample.jpg` 〜 `cat_00005_sample.jpg`）を確認。
- **`run_bench.ps1` → `parse_perf.py` 一巡確認**:
  - 生成ログ 4 件（`001_sample_perf_oclON.log`, `001_sample_bench_oclON.log`, `001_sample_perf_oclOFF.log`, `001_sample_bench_oclOFF.log`）、すべて `exit=0`。
  - `actual_opencl`: ON 側が `ON_GPU`、OFF 側が `OFF` として正しく判定された。
  - `scores.csv` 出力（全 12 行・定義どおりの 6 列 `file,module,opencl,seconds,tiling_tiles,peak_rss_mb`）を確認：

```csv
file,module,opencl,seconds,tiling_tiles,peak_rss_mb
sample.jpg,bench:exposure,OFF,0.00015,0,233.9
sample.jpg,bench:exposure,ON_GPU,5e-05,0,228.87
sample.jpg,exposure,OFF,0.001,0,232.67
sample.jpg,colorin,OFF,0.002,0,232.67
sample.jpg,colorout,OFF,0.001,0,232.67
sample.jpg,finalscale,OFF,0.001,0,232.67
sample.jpg,TOTAL_PIXELPIPE,OFF,0.005,0,232.67
sample.jpg,exposure,ON_GPU,0.006,0,261.39
sample.jpg,colorin,ON_GPU,0.003,0,261.39
sample.jpg,colorout,ON_GPU,0.002,0,261.39
sample.jpg,finalscale,ON_GPU,0.001,0,261.39
sample.jpg,TOTAL_PIXELPIPE,ON_GPU,0.014,0,261.39
```

---

## 3. 本実行（デスクトップ RTX 3080）時の注意点

1. **初回実行の OpenCL カーネルコンパイル時間を除外する**:
   - 新規の `CacheDir` で最初に 1 回走らせると OpenCL カーネルの JIT コンパイルが走るため、本計測前にテスト 1 枚でウォームアップ実行（`cached_v6_kernels_*` 生成）を済ませてから本番ペアを回すこと。
2. **「ON のつもりが OFF」の監視**:
   - `scores.csv` の `opencl` 列に `ON_FALLBACK_CPU` や `ON_MIXED` が出た場合は、darktable が自動無効化または一部モジュールを CPU フォールバックしている。`perf-logs/<timestamp>/` 内の該当生ログで `[opencl_init]` と `tiling` 状況を確認すること。
3. **`--bench-module` 対象のモジュール有効状態**:
   - `--bench-module` は XMP / 履歴で有効になっているモジュールに対して 50 回反復を実行する。`agx` と `filmicrgb` は通常排他で使うため、それぞれを有効にした XMP ペアを用意して `pairs.csv` に並べること。
4. **`PythonExe` の指定**:
   - 検証環境のようにシステム `PATH` の `python` が別の環境（Inkscape 同梱等）を指す場合があるため、デスクトップでも `python --version` を確認し、必要に応じて `-PythonExe (py -3.13 -c "import sys; print(sys.executable)")` のように明示指定すること。
5. **カタログ生成のディスク容量**:
   - `make_catalog.py` で 10,000 枚を生成する際、1 枚 50 MB の RAW を実コピーすると約 500 GB を消費する。同一 NTFS ボリューム上でカタログ規模テストのみ行う場合は `--hardlink` の使用を推奨。
