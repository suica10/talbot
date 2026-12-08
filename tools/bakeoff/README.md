# TALBOT Phase 2 Bake-off Execution Kit (`tools/bakeoff/`)

Phase 2（意味マスク＋生成除去）のモデル選定 bake-off（スプリント W1〜）を即実行するための準備スクリプト一式です。RTX 3080 (10GB) / RTX A2000 (8GB) など異なる VRAM 環境でそのまま動作します（VRAM 固定値なし、候補ごとにモデルを解放）。

---

## 1. セットアップ（Windows / PowerShell）

既存の Python 3.15 等には一切触れず、`py -3.13` で隔離された `.venv` を作成します。

```powershell
cd tools\bakeoff
powershell -ExecutionPolicy Bypass -File .\setup_env.ps1
```

オプション例：
- CUDA 12.4 / 12.8 / CPU を指定する場合: `.\setup_env.ps1 -CudaIndex cu124` / `-CudaIndex cpu`
- venv 出力先を変える場合: `.\setup_env.ps1 -VenvDir C:\venvs\talbot-bakeoff`

有効化：
```powershell
.\.venv\Scripts\Activate.ps1
```

---

## 2. 入力フォルダ構成の約束

```text
<dataset_root>/
  images/          # 評価対象画像（JPG / PNG / TIFF 等。実写真は外部送信厳禁）
  ref_masks/       # 採点用参照マスク PNG（images と同ステム名: <stem>.png、uint8 0..255）
  inpaint_masks/   # Candidate G (LaMa) 用マスク PNG（<stem>.png または <stem>_mask.png）
  clicks.json      # Candidate E 用クリック座標（任意）
```

`clicks.json` の書式：
```json
{
  "sample01.jpg": {
    "hair": [[320, 140, 1], [320, 480, 0]]
  }
}
```
（各点は `[x, y, label]`、`1` = 前景、`0` = 背景。未指定時は画像中央 1 点フォールバック）

---

## 3. Hugging Face トークンの渡し方（Candidate A: SAM 3.1）

Candidate A（SAM 3.1）は Hugging Face のゲート付きリポジトリであり、**事前にブラウザ上でライセンス同意を済ませたアカウントのトークンが必要**です。本スクリプトはログインや同意操作を行いません。

```powershell
$env:HF_TOKEN = "hf_xxxxxxxxxxxxxxxxxxxxxxxx"
```

- `HF_TOKEN` 未設定またはライセンス未同意の環境では、**Candidate A だけが「未取得（`skipped_unacquired`）」として明示的にスキップされ、B / E / F / G はそのまま実行可能**です。

---

## 4. 初回自動ダウンロード先と目安容量

| 候補 | モデル ID（既定） | 保存先キャッシュ | 目安容量 |
| :--- | :--- | :--- | ---: |
| **A** | `facebook/sam3.1`（ゲート付き・要事前同意） | `%USERPROFILE%\.cache\huggingface\hub\` | ゲート公開仕様に依存 |
| **B** | `IDEA-Research/grounding-dino-tiny` + `facebook/sam2.1-hiera-base-plus` | `%USERPROFILE%\.cache\huggingface\hub\` | 約 0.69 GB + 約 0.32 GB（計 ~1.0 GB） |
| **E** | `facebook/sam2.1-hiera-base-plus`（B とキャッシュ共有） | `%USERPROFILE%\.cache\huggingface\hub\` | 約 0.32 GB |
| **F** | `hustvl/vitmatte-small-composition-1k` | `%USERPROFILE%\.cache\huggingface\hub\` | 約 0.11 GB |
| **G** | `big-lama.pt`（`torch.hub` 経由で直接 TorchScript ロード） | `%USERPROFILE%\.cache\torch\hub\checkpoints\` | 約 0.20 GB |

※ キャッシュ先を変更したい場合は `HF_HOME` / `TORCH_HOME` 環境変数を設定してください。

---

## 5. 各スクリプトの実行方法

### 5.1 データ棚卸し（`inventory.py`）
画像ヘッダ（寸法・形式・枚数）のみ読み取り、ピクセル展開や外部送信は一切行いません。
```powershell
python inventory.py --dir <dataset_root>\images --out outputs\inventory.md
```

### 5.2 意味マスク・マッティング候補実行（`run_candidates.py`）
プロンプト表記ゆれは `prompts.json`（クラスごとに最低 3 表記定義済み）で差し替え可能です。
```powershell
# 例: B と E を hair クラス全表記ゆれで実行
python run_candidates.py `
  --images <dataset_root>\images `
  --classes hair `
  --prompts prompts.json `
  --candidates B,E `
  --clicks <dataset_root>\clicks.json `
  --out outputs\candidates

# 例: A/B の勝者マスクに対して F (ViTMatte) を適用
python run_candidates.py `
  --images <dataset_root>\images `
  --classes hair `
  --candidates F `
  --base-mask-dir outputs\candidates\B\hair\v0 `
  --out outputs\candidates
```
出力: `<out>/<candidate>/<class>/<variant>/<stem>.png` および `<out>/run_log.{json,csv}`（秒数・ピーク VRAM MB）。

### 5.3 生成除去ランナー（`run_inpaint.py` / Candidate G: LaMa）
```powershell
python run_inpaint.py `
  --images <dataset_root>\images `
  --masks <dataset_root>\inpaint_masks `
  --dilate 4 `
  --out outputs\inpaint
```
出力: `<out>/<stem>_inpainted.png` および `<out>/inpaint_log.{json,csv}`。

### 5.4 採点・オーバーレイ生成（`score.py`）
参照マスクとの IoU、境界 F スコア（既定許容 2px）、重ね合わせ PNG（TP=緑, FP=赤, FN=青）を生成し、`scores.csv` に追記します。
```powershell
python score.py `
  --pred outputs\candidates\B\hair\v0 `
  --ref <dataset_root>\ref_masks `
  --images <dataset_root>\images `
  --candidate B `
  --class-name hair `
  --tolerance 2 `
  --overlays outputs\overlays `
  --csv outputs\scores.csv
```
