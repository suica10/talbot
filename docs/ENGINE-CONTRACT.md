# TALBOT AI Engine Task Contract Specification (`v1.0-draft`)

- 作成日: 2026-12-08
- 対象ブランチ: `talbot/engine-contract`（ベース: `talbot/5.6.2-base` / darktable `release-5.6.2`）
- ステータス: **設計書（コード実装なし）**

---

## 0. 目的とアーキテクチャ原則

TALBOT の AI 機能は、ライセンス境界と配布形態を明確に分離した **二層構造** を採る。

| 層 | ライセンス | 責務 | 禁止事項 |
| :--- | :--- | :--- | :--- |
| **開く層（本体グルー）** | GPL-3.0-or-later | darktable パイプラインからの画像/ROI 切り出し、ジョブ投入・進捗表示、結果（マスク・点群・変位場・差分パッチ・色パラメータ）の非破壊履歴への取り込み | 特定モデル固有の前処理・重み構造・推論ロジックを本体へ持ち込まない |
| **閉じる層（AI エンジン）** | プロプライエタリ | 推論実行、マッティング、タイル分割/合成、自前モデル管理、学習・最適化パイプライン | 本体メモリ空間への直接リンク（必ず別プロセス IPC または HTTPS API 境界を挟む） |

### 設計原則
1. **クリーンルーム設計**: 本仕様は darktable 公開コードベースおよび機能要件のみから設計する。
2. **単一契約・二重トランスポート**: 「ローカル別プロセス実行」と「サーバー API 実行」は、**同一の JSON メタデータ＋バイナリペイロード参照契約**を共有する（二重定義しない）。
3. **汎用グルーの維持**: 本体グルーはタスク種別（F1〜F6）と標準データ型のみを知り、モデル固有のハイパーパラメータは `model_id` とスキーマ検証付き `params` オブジェクトで透過的に渡す。
4. **非破壊編集との整合**: すべてのエンジン出力は darktable の履歴スタック・マスク機構・`distort_hash` ベースのキャッシュ無効化と整合する形で取り込む。

---

## 1. タスク種別（基盤 F1〜F6）

将来の機能拡張で契約を破壊しないよう、全 AI/高度レタッチ機能を 6 つの基本タスク種別（`task_type`）に分類する。

| ID | `task_type` | 概要 | 主な入力 | 主な出力 | 想定ユースケース例 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **F1** | `semantic_parse` | 意味パース（クラス名 → マスク） | 画像（＋任意 ROI / プロンプト点・矩形）、要求クラス名配列 `classes[]` | クラス別グレースケールマスク配列（＋信頼度） | 空、人物、肌、髪、目、歯、服、背景の自動マスク生成 |
| **F2** | `landmark_detect` | 顔・体のランドマーク検出 | 画像（＋任意 ROI）、検出対象 `targets[]`（`face`, `body`, `hand` 等）、`schema_version` | 正規化座標点群＋信頼度＋バウンディングボックス＋人物 ID | リシェイプ、目・歯・メイク・体型補正の基準点抽出 |
| **F3** | `mask_guided_process` | マスク駆動の古典画像処理要求 | 画像（＋任意 ROI）、1 つ以上のマスク参照、処理種別 `op`（`freq_sep_smooth`, `color_shift`, `deblemish`, `teeth_whiten` 等）＋汎用パラメータ | 処理済み ROI 画像（または差分パッチ）＋適用アルファ | 美肌（周波数分離系平滑化）、歯・目・服の色/質感補正 |
| **F4** | `warp_field` | ランドマーク駆動の変形フィールド出力 | 画像寸法（＋任意画像/ROI）、ランドマークセット（F2 出力）、変形パラメータ（部位別強度等） | 2ch float32 相対変位場 `(dx, dy)`（正規化またはピクセル単位）＋有効マスク | 顔・体型・服のリシェイプ（本体またはエンジンでリサンプリング適用） |
| **F5** | `generative_edit` | 生成系処理（インペインティング等） | 画像（＋任意 ROI）、編集対象マスク、モード（`remove`, `fill`, `bg_replace` 等）、シード値 `seed` | 生成済み ROI 画像＋合成用フェザーアルファ＋再現用メタデータ | 不要物除去、背景補完・差し替え |
| **F6** | `color_stats` | 色統計・カラーマッチ | ソース画像（＋任意参照画像またはターゲットスタイル ID）、任意マスク | 色統計量・変換パラメータ（3D LUT / 3×3 行列 / CDL / トーンカーブ等） | カラーマッチ、ルック転写、肌トーン統一 |

> **パイプライン合成（任意拡張）**: 単一ジョブ内での多段実行が必要な場合は、将来的に `task_type: "pipeline"`（F1〜F6 の DAG 配列）を追加可能な拡張ポイントとして予約する（v1.0 では単一タスク基本）。

---

## 2. データ形式

### 2.1 画像（`ImageBuffer`）
darktable の内部パイプライン（32bit 浮動小数点、シーン参照線形 RGB）との精度劣化・色ズレを防ぐため、以下を標準とする。

- **ピクセル形式**:
  - 推奨（高精度）: `f32_rgb`（32-bit IEEE 754 float, interleaved RGB, 3ch）または `f16_rgb`（転送量半減オプション、サーバー API 向け）
  - 補助（プレビュー/軽量推論向け）: `u8_srgb` / `u16_rgb`
- **色空間（`color_space`）**:
  - `linear_rec2020`（darktable 既定ワーキングプロファイルと一致、推奨）
  - `linear_rec709`（`dt_restore_run_user_pipe_roi` 等との互換）
  - `srgb`（`u8_srgb` 指定時のみ）
  - 値域: 線形空間では `[0.0, 1.0]` を基準としつつ、HDR ハイライトの `> 1.0` 値を許容する（エンジン側で必要に応じトーンマップ／クリップし、出力時は元の線形スケールへ戻す契約）。
- **ROI（部分矩形）指定**:
  - 座標系は **入力画像フルサイズ基準のピクセル整数座標** `roi: { x, y, width, height }` と、元画像全体サイズ `full_size: { width, height }` を常に併記する。
  - `roi` 省略時は画像全体を表す。
- **バイナリ受け渡し（`BinaryRef`）**:
  - ローカル実行: `scheme: "shm"`（共有メモリ名＋オフセット＋サイズ）または `scheme: "file"`（一時 mmap ファイルパス）。ゼロコピーに近い高速転送を実現し、JSON 内に画素データを埋め込まない。
  - サーバー実行: `scheme: "upload_id"`（事前アップロード済みオブジェクト ID）または `scheme: "https_presigned"`（署名付き URL による直接 PUT/GET）。

### 2.2 マスク（`MaskBuffer`）
- **形式**: 1ch グレースケールラスタ。
  - 標準: `f32`（値域 `[0.0, 1.0]`、darktable の `dt_seg_compute_mask` および `raster_mask` 表現と完全一致）
  - 圧縮転送用: `u8`（`0..255` を `[0.0, 1.0]` に線形マッピング）または `u16`（PNG/Zstd 圧縮可）。
- **解像度**: 必ず `width`, `height` および対応する元画像上の配置矩形 `bbox`（省略時は全画面）を明示する。元画像と解像度が異なる場合はバイリニア／バイキュービック補間を既定とする。
- **フェザー / マッティングの扱い**:
  - マスク値は **ソフトアルファ（連続値 `[0.0, 1.0]`）** を基本とし、エッジマッティング（髪の毛等の半透明境界）をエンジン側で表現可能にする。
  - 契約メタデータに `edge_kind: "hard" | "soft_alpha" | "guided_refined"` と `recommended_feather_px` を含め、本体側での二重ぼかしを防ぐ。

### 2.3 ランドマーク（`LandmarkSet`）
- **座標系**: 元画像全体に対する **正規化座標 `[0.0, 1.0] × [0.0, 1.0]`**（左上が `(0.0, 0.0)`、右下が `(1.0, 1.0)`、画像外推論点は範囲外値も許容）。ROI 切り出し時でも、契約上のランドマーク座標は常にフル画像正規化座標へ戻して返す。
- **点のデータ構造**: `{ id: int, name?: string, x: float, y: float, z?: float, confidence: float [0..1], visibility?: float [0..1] }`
- **点の意味づけのバージョニング**:
  - `landmark_schema` を必須フィールドとする（例: `"talbot.face.v1"`, `"talbot.body.v1"`）。
  - スキーマバージョンが一致する限り、点インデックスと解剖学的意味（例: 左目内角、口角等）は不変とする。点の追加は新スキーマバージョン（`v2`）または名前付き拡張配列で行う。

### 2.4 100MP 級画像でのタイル分割・縮小の線引き
100MP（例: 11648×8736、f32 RGB で約 1.2 GB）を安全に扱うため、責務の境界を以下のように明確化する。

| 処理 | 責務 | 契約上の表現 |
| :--- | :--- | :--- |
| 推論用の内部タイル分割・オーバーラップブレンディング・VRAM OOM 時のタイルサイズ自動縮小 | **エンジン側**（呼び出し側は意識しない） | 呼び出し側は論理画像または編集 ROI を 1 つ渡すのみ。内部タイルサイズは契約に出さない。 |
| プレビュー用の事前縮小送信 vs 書き出し用のフル解像度送信 | **本体グルー側** | `execution_hint: "interactive_preview" | "full_export"` と `input.scale_from_full`（縮小率）を指定。 |
| サーバー転送時の帯域削減（部分編集時の ROI 切り出し＋コンテキスト余白） | **本体グルー側（任意）** | `roi`（編集対象）＋ `context_roi`（周囲文脈を含む切り出し範囲）を指定可能。 |
| 縮小推論結果のフル解像度へのアップサンプリング（マスクのガイド付きアップサンプリング等） | **エンジン側（既定）**、または本体側でのラスタ補間 | 出力メタデータの `width, height` と `upsample_hint` で明示。 |

---

## 3. 実行場所の抽象化（ローカル別プロセス / サーバー API）

### 3.1 共通の非同期ジョブモデル
ローカル実行・サーバー実行とも、以下の **同一 REST/RPC セマンティクス** を採用する。

1. **見積り（任意・サーバー実行時は推奨）**: `POST /v1/jobs/estimate`
   - 入力: タスク要求メタデータ（画像バイナリ不要、寸法・モデル ID・タスク種別のみ）
   - 出力: `{ quote_id, expires_at, execution_target, estimated_credits, current_balance, currency_unit, requires_user_consent }`
2. **ジョブ投入**: `POST /v1/jobs`
   - 入力: `{ contract_version, task_type, model_id, input, params, execution_hint, accepted_quote_id? }`
   - 出力: `{ job_id, status: "queued" | "running", poll_after_ms }`
3. **進捗照会**: `GET /v1/jobs/{job_id}`（ローカル IPC ではイベントプッシュ／SSE も可）
   - 出力: `{ job_id, status: "queued" | "running" | "succeeded" | "partial_success" | "failed" | "cancelled", progress: 0.0..1.0, stage?: string, eta_ms?, error? }`
4. **キャンセル**: `POST /v1/jobs/{job_id}/cancel`
5. **結果取得**: `GET /v1/jobs/{job_id}/result`
   - 出力: `{ job_id, contract_version, task_type, status, outputs: [...], metrics: { elapsed_ms, device, credits_charged? }, warnings?: [...] }`

### 3.2 トランスポート層の対応
| 項目 | ローカル別プロセス実行 | サーバー API 実行 |
| :--- | :--- | :--- |
| 接続先 | Windows Named Pipe (`\\.\pipe\talbot-engine-<uid>`) / Unix Domain Socket（フォールバック: `127.0.0.1` エフェメラルポート HTTP） | `https://api.<talbot-domain>/v1/...`（TLS 1.3） |
| バイナリ受け渡し | `shm`（共有メモリ）または `file`（mmap 一時ファイル） | `upload_id` / `https_presigned`（圧縮 `f16` / Zstd 対応） |
| 認証 | プロセス起動時共有のローカルワンタイムトークン（OS 権限分離） | **パスキー（WebAuthn / FIDO2）前提**で取得したセッショントークン（`Authorization: Bearer <token>`）。パスキー認証フロー詳細は本契約範囲外。 |
| クレジット | `estimated_credits: 0`、`requires_user_consent: false` | `POST /v1/jobs/estimate` で単価・残高・消費見積りを取得し、UI でユーザー了承後に `accepted_quote_id` を付けて実行。課金ロジック自体は範囲外。 |

---

## 4. モデル管理と本家 darktable 5.6 AI 基盤との関係

### 4.1 拡張モデルレジストリ（`GET /v1/models`）
本契約が扱うモデルメタデータは以下のフィールドを必須とする：

```json
{
  "model_id": "talbot.semantic.portrait.v1",
  "version": "1.2.0",
  "min_contract_version": "1.0",
  "supported_tasks": ["semantic_parse"],
  "execution_targets": ["local", "server"],
  "license_tag": "proprietary_local",
  "redistributable": false,
  "credit_cost_class": "standard",
  "capabilities": {
    "classes": ["skin", "hair", "eyes", "teeth", "lips", "clothes", "background"],
    "max_recommended_mp": 100
  }
}
```

- **`license_tag` の分類**（OSS 公開境界と配布可否を明確化）：
  - `oss_redistributable`: GPL/MIT/Apache 等、OSS として再配布可能なモデル
  - `proprietary_local`: プロプライエタリだがユーザー端末へダウンロードしてローカル推論可能（再配布不可）
  - `server_only`: 重みを端末へ配布せずサーバー API 専用で提供

### 4.2 本家 darktable 5.6 AI 基盤との線引き

darktable 5.6.2 には既にインプロセス ONNX Runtime 基盤（`src/ai/backend.h`、`data/ai_models.json` の 5 モデル：`mask-object-sam21-small`, `mask-object-segnext-b2hq`, `denoise-nind`, `rawdenoise-nind`, `upscale-realplksr`）が存在する。TALBOT では以下のように明確に役割を分ける。

| 領域 | 担当 | 理由 |
| :--- | :--- | :--- |
| 既存 5 モデル（SAM2.1 / SegNext / NIND Denoise / RawNIND / RealPLKSR）の実行・設定 UI・ダウンロード | **本家 darktable 5.6 基盤をそのまま維持** | 上流互換性と GPL 完結性を維持し、不要な書き換えや上流マージ時のコンフリクトを避ける。 |
| 既存マスク取り込み機構（`dt_masks_form_t` / `raster_mask`）および `distort_hash` ベースのキャッシュ無効化 | **本家 5.6 の仕組みを再利用** | F1（意味パース）の出力マスクを darktable 標準マスクとして全 IOP モジュールから利用可能にするため。 |
| F1（多クラス意味パース）・F2（顔/体ランドマーク）・F3（マスク駆動レタッチ）・F4（ワープ）・F5（生成除去）・F6（カラーマッチ）およびサーバー実行・クレジット管理・プロプライエタリモデル | **本契約（外部エンジン層）で新規拡張** | GPL 層とプロプライエタリ層をプロセス境界で分離し、ローカル/サーバーを統一契約で扱うため。 |

---

## 5. 非破壊編集との整合（darktable 履歴・XMP への位置づけ）

エンジン出力を darktable の非破壊ワークフローに統合するルールを以下に定める。

| タスク種別 | darktable 側での保持形態 | 幾何変更（クロップ・回転・レンズ補正）時の挙動 | XMP / 本家 darktable 互換性 |
| :--- | :--- | :--- | :--- |
| **F1 意味マスク** | 既存のラスタマスク / オブジェクトマスク機構へ取り込み、IOP のマスク入力として使用 | `distort_hash` 変化を検知して再生成または座標変換 | 既存マスク機構に乗せるため影響を最小化 |
| **F2 ランドマーク** | 内部キャッシュ（`imgid` + `distort_hash` キー）および必要に応じ専用 IOP パラメータに保存 | 幾何変換行列の順変換で追従、または再検出 | 編集パラメータの補助データ扱い |
| **F3 マスク駆動処理** | 専用/汎用 IOP モジュールのパラメータ（マスク参照＋強度・半径等）として履歴記録 | パイプライン再評価時に再適用 | 標準 IOP パラメータとして履歴保存 |
| **F4 ワープ** | ワープ IOP のパラメータ（ランドマーク参照＋部位別強度）＋変位場キャッシュ | キャッシュ無効化後、変位場を再計算してリサンプリング | 数値パラメータが正であり完全非破壊 |
| **F5 生成編集** | **ROI 差分パッチ（生成画素＋フェザーアルファ）をキャッシュ保持**し、専用 IOP が非破壊合成。ジョブパラメータ（`model_id`, `seed`, `mask`, `roi`）を履歴へ保存 | 幾何変更前は元のパイプライン位置で合成。キャッシュ喪失時は履歴のパラメータと `seed` から再生成要求が可能 | 元 RAW は一切変更しない（重たい画素データは XMP に入れずローカルキャッシュ管理） |
| **F6 色統計** | 適用パラメータ（LUT / CDL / 強度）を IOP 履歴へ純粋な数値として保存 | 通常のカラー IOP と同様に完全再計算可能 | 完全非破壊・軽量 |

---

## 6. バージョニングとエラー形式

### 6.1 バージョニングと互換性ポリシー
- 契約バージョンは **`MAJOR.MINOR`**（例: `1.0`）とし、ハンドシェイク（`GET /v1/capabilities`）で双方の対応範囲を交換する。
- **独立更新ポリシー**:
  - `MINOR` 更新（例: `1.0` → `1.1`）は **後方互換のみ**（フィールド追加、新タスク種別追加、新エラーコード追加）。未知のフィールドは双方とも無視する（Ignore Unknown Fields）。
  - `MAJOR` 更新（例: `1.x` → `2.0`）のみ破壊的変更を許容。サーバー/エンジンは旧 MAJOR（少なくとも 1 世代）を併存提供し、本体グルーとエンジンの独立アップデートを可能にする。
- バイナリ形式やランドマーク点群定義は `contract_version` とは独立に `landmark_schema` 等でバージョン管理する。

### 6.2 エラー形式と部分成功

エラーレスポンスは以下の統一構造とする：

```json
{
  "error": {
    "code": "INSUFFICIENT_CREDITS",
    "category": "billing",
    "retryable": false,
    "message": "Not enough credits to execute this job.",
    "details": {
      "required_credits": 5,
      "available_credits": 2
    }
  }
}
```

| エラーコード（代表） | `category` | `retryable` | 想定状況とグルー側動作 |
| :--- | :--- | :--- | :--- |
| `INVALID_INPUT` | `client` | `false` | 不正な ROI、非対応色空間、破損バッファ。パラメータ検証エラー表示 |
| `UNSUPPORTED_CONTRACT` | `client` | `false` | 契約 MAJOR 不一致。本体またはエンジンの更新を案内 |
| `MODEL_NOT_INSTALLED` | `model` | `true` | ローカルモデル未取得。モデル管理 UI へ誘導 |
| `MODEL_LICENSE_RESTRICTED` | `model` | `false` | `server_only` モデルをローカル指定等。サーバー実行を提案 |
| `RESOURCE_EXHAUSTED` | `resource` | `true` | VRAM OOM / メモリ不足。CPU フォールバックまたは解像度縮小を提案 |
| `INSUFFICIENT_CREDITS` | `billing` | `false` | サーバー実行時の残高不足。購入/プラン案内を表示 |
| `QUOTE_EXPIRED` | `billing` | `true` | 見積り `quote_id` の有効期限切れ。再見積りを実行 |
| `AUTH_REQUIRED` / `AUTH_EXPIRED` | `auth` | `true` | パスキーセッション未認証/失効。再認証フローを起動 |
| `ENGINE_UNAVAILABLE` | `transport` | `true` | ローカルプロセス未起動またはネットワーク断。再起動/リトライ |
| `CANCELLED` | `lifecycle` | `false` | ユーザーキャンセル |

- **部分成功（`status: "partial_success"`）の扱い**:
  - 例: F1 で `["skin", "hair", "teeth"]` を要求し、`skin` と `hair` は生成できたが画像内に `teeth` が検出されなかった場合、または複数顔のうち一部のみランドマーク検出できた場合。
  - `outputs` 配列に成功分をすべて格納した上で、`warnings[]` に `{ target, code, message }` を記録して返す。本体グルーは成功分を取り込みつつ、未検出項目を非致命的通知として扱う。
