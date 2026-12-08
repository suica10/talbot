# REPORT-005: Phase 2 bake-off 実行準備パッケージ

- 作成日: 2026-12-08
- ブランチ: `talbot/bakeoff-prep`（ベース: `talbot/5.6.2-base`）
- 種別: 実行準備パッケージの作成・スモーク検証（本実行・実写真評価なし、darktable 本体コード変更なし）

---

## 1. 成果物一覧（`tools/bakeoff/` 配下）

| ファイル | 役割 |
| :--- | :--- |
| `tools/bakeoff/setup_env.ps1` | Windows / PowerShell 用環境構築スクリプト。`py -3.13` のみを使用して隔離 `.venv` を作成（既存 Python 3.15 等には非接触）、CUDA 版 PyTorch・Transformers・SciPy 等を導入し、CUDA 有効性と GPU 名・VRAM を動的表示して検証。 |
| `tools/bakeoff/prompts.json` | クラス別プロンプト表記ゆれ設定ファイル（`hair`, `sky`, `person`, `skin`, `teeth`, `eyes`, `clothes`, `background` の 8 クラス各 3 表記を定義、差し替え可能）。 |
| `tools/bakeoff/run_candidates.py` | 候補 A（SAM 3.1・HF ゲート対応）/ B（GroundingDINO → SAM 2.1）/ E（SAM 2.1 クリック）/ F（A または B 勝者＋ViTMatte）を実行し、マスク PNG と `run_log.{json,csv}`（秒数・ピーク VRAM MB）を出力。候補ごとに GPU メモリを解放し、VRAM 固定値を持たない設計。 |
| `tools/bakeoff/run_inpaint.py` | 候補 G（LaMa: `big-lama.pt` TorchScript 直接ロード）を実行し、除去結果 PNG と `inpaint_log.{json,csv}`（秒数・ピーク VRAM MB）を出力。 |
| `tools/bakeoff/score.py` | 参照マスクとの IoU、境界 F スコア（既定許容 2px）、重ね合わせ PNG（TP=緑 / FP=赤 / FN=青）を生成し、`scores.csv` へ追記。 |
| `tools/bakeoff/inventory.py` | 指定フォルダの画像枚数・形式別内訳・ヘッダ寸法のみを集計して Markdown 出力（ピクセル展開・外部送信なし）。 |
| `tools/bakeoff/README.md` | セットアップ、入力フォルダ構成、`HF_TOKEN` 環境変数の渡し方、初回自動ダウンロード先・目安容量、各スクリプトの実行例を記載。 |
| `tools/bakeoff/.gitignore` | `.venv/`, `outputs/`, `__pycache__/` 等を Git 管理対象外に指定。 |

---

## 2. 検証結果（検証環境: Windows 11 / Python 3.13.3 / PyTorch 2.14.1+cu126 / Transformers 5.27.0 / Quadro P400 2GB）

### 2.1 環境構築・CLI 検証
- `setup_env.ps1`: 正常完了。`CUDA avail: True`, `GPU [0]: Quadro P400 (2.00 GB VRAM)` を確認。
- 全 4 スクリプト（`run_candidates.py`, `run_inpaint.py`, `score.py`, `inventory.py`）の `--help` 正常応答（ExitCode 0）、および必須引数欠落時の明確なエラー出力（ExitCode 2）を確認。
- `inventory.py`: 256×256 の合成ダミー画像（`dummy_circle.png`）で形式・枚数・ヘッダ寸法の Markdown 出力を確認。

### 2.2 合成ダミー画像（256×256）での候補スモークテスト結果

※ 実写真は一切使用せず、スクリプト内で生成した単一円ダミー PNG のみで実施。

| 候補 | モデル | 結果 | 処理時間 | ピーク VRAM | 備考 |
| :--- | :--- | :--- | ---: | ---: | :--- |
| **A** | `facebook/sam3.1` | **スキップ（仕様どおり）** | — | — | `HF_TOKEN` 未設定のため `skipped_unacquired` を出力し、後続の B / E を止めずに継続。 |
| **B** | `IDEA-Research/grounding-dino-tiny` → `facebook/sam2.1-hiera-base-plus` | **OK（CUDA 完走）** | `7.57s` | `1618.44 MB` | `boxes=1`、マスク PNG 出力およびログ記録を確認。 |
| **E** | `facebook/sam2.1-hiera-base-plus`（クリック） | **OK（CUDA 完走）** | `2.40s` | `375.73 MB` | 中央 1 点フォールバック、`best_iou=0.988`。`score.py` 採点で `IoU=0.9991`, `BF@2px=1.0000`・オーバーレイ PNG・`scores.csv` 追記を確認。 |
| **G** | `big-lama.pt`（LaMa） | **OK（CUDA 完走）** | `1.90s` | `230.14 MB` | `big-lama.pt`（196 MB）自動取得→推論→`dummy_circle_inpainted.png` 出力を確認。 |
| **F** | `hustvl/vitmatte-small-composition-1k` | **未実行（構文・CLI 確認のみ）** | — | — | 今回のスモークでは B / E / G の実推論を優先し、F の重み取得・実推論は W1 本実行側で実施予定。 |

### 2.3 検証中に発見・修正した実装課題
1. **PowerShell 5.1 の `param()` 内 `$PSScriptRoot` 空文字**: `setup_env.ps1` のデフォルト値評価をスクリプト本体へ移して修正。
2. **`simple-lama-inpainting` と Python 3.13 / NumPy 2.x の非互換**: `simple-lama-inpainting` が `numpy<2` を要求してソースビルド失敗したため、依存を外し `run_inpaint.py` 内で `torch.jit.load` により `big-lama.pt` を直接ロードする方式へ改善。

---

## 3. W1 本実行時の注意点

1. **Candidate A（SAM 3.1）実行前の準備**:
   - ブラウザで Hugging Face のライセンス同意を済ませたアカウントのトークンを `$env:HF_TOKEN = "hf_..."` で設定してから `run_candidates.py` を実行すること。また、実公開時のリポジトリ ID が既定値（`facebook/sam3.1`）と異なる場合は `--sam3-model <repo_id>` で上書き指定可能。
2. **初回実行時のダウンロード時間とディスク容量**:
   - 候補 B / E / F / G 合計で約 1.3 GB のモデル重みが `%USERPROFILE%\.cache\huggingface\hub` および `%USERPROFILE%\.cache\torch\hub\checkpoints` へ自動ダウンロードされる（回線速度により数分〜十数分かかるため、W1 開始前に 1 枚ダミー実行で事前キャッシュ推奨）。
3. **Windows での symlink 警告**:
   - 開発者モード無効の Windows では `huggingface_hub` が symlink 非対応の警告を出すが動作に支障はない（気になる場合は `$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"`）。
4. **RTX 3080 (10GB) / RTX A2000 (8GB) での高解像度画像運用**:
   - 高解像度（24MP〜100MP）をそのまま投入すると ViTMatte（F）や LaMa（G）で VRAM 超過する可能性があるため、評価セットの解像度統一（例: 長辺 2048px 等）または `--dtype fp16`（CUDA 既定）を揃えて比較すること。
5. **Candidate E のクリック座標**:
   - ベースライン評価の再現性確保のため、`clicks.json` に画像ごとの前景/背景クリック座標を固定記録して渡すこと（未指定時は画像中央 1 点フォールバックとなる）。
