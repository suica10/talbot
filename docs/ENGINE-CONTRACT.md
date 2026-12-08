# TALBOT AI Engine Task Contract Specification (`v1.2`)

- 作成日: 2026-12-08
- 改訂日: 2026-12-08（`v1.2`）
- 対象ブランチ: `talbot/engine-contract`（ベース: `talbot/5.6.2-base` / darktable `release-5.6.2`）
- ステータス: **設計書（コード実装なし）**

### 改訂履歴
- **`v1.2` (2026-12-08)**: 指示書 #008（垂直スライス試作 #007 フィードバック）の決定 6 件を反映
  1. Windows ローカル IPC の第一選択を **AF_UNIX ドメインソケット** へ変更し、Named Pipe を第一選択から外した（**#004 決定 1 の Named Pipe 第一選択を本決定で改訂**）。`libcurl` + Python `socket` による全 OS 単一の HTTP クライアント実装を前提とする
  2. `BinaryRef` に IEEE 754 little-endian・packed 配列（`stride` 省略時の既定式）を明記し、`DELETE /v1/jobs/{job_id}`（出力一時ファイル破棄）および `owner_cleanup` 責務規約を追加
  3. ローカル実行向けに `f32_rgba`（4ch interleaved、alpha 無視）を `pixel_format` 候補へ追加（サーバー転送は `f32_rgb` / `f16_rgb` のまま）
  4. 全エンドポイントのトップレベル JSON キー例と HTTP ステータスコード表（`200`/`202`/`400`/`404`/`409`）を付録 A として追加・固定
  5. `GET /v1/capabilities` に `requires_estimate` を追加し、ローカルは `estimate` 省略可、サーバーは必須と明記
  6. §5 の F1 行に永続化の二段構成（ランタイムは `raster_masks` へ供給、セッション跨ぎは `cachedir` のマスクバイナリキャッシュ（`imgid`＋`distort_hash` キー）＋履歴の `(model_id, model_version, classes)` で再読込／再生成）を明記
- **`v1.1` (2026-12-08)**: 指示書 #004 の決定 5 件を反映
  1. ローカル IPC の第一選択プロトコルを HTTP/1.1 + JSON（Named Pipe / Unix Domain Socket 上）に確定（gRPC / MsgPack は不採用）
  2. F5 パッチキャッシュを `cachedir` 主置きに確定（写真フォルダ横サイドカー不採用）、キャッシュ喪失時はモデルバージョン固定＋`seed` で再生成（サーバーの旧モデルバージョン提供前提を明記）
  3. モデル一覧 UI を本家 5.6 と TALBOT エンジンで統合表示し、出自バッジ判定用フィールド `origin` をレジストリ応答へ追加
  4. F3 / F4 の実行位置をハイブリッド方針（対話処理は本体 IOP 適用、重い一発処理はエンジン計算）に確定
  5. 認証トークン保存先を darktable 既存の `pwstorage`（OS 資格情報ストア）に確定（エンジン側での独自資格情報管理を禁止）
- **`v1.0-draft` (2026-12-08)**: 初版作成（F1〜F6・データ形式・非同期ジョブモデル・モデル管理・非破壊統合・バージョニング/エラー定義）

---

## 0. 目的とアーキテクチャ原則

TALBOT の AI 機能は、ライセンス境界と配布形態を明確に分離した **二層構造** を採る。

| 層 | ライセンス | 責務 | 禁止事項 |
| :--- | :--- | :--- | :--- |
| **開く層（本体グルー）** | GPL-3.0-or-later | darktable パイプラインからの画像/ROI 切り出し、ジョブ投入・進捗表示、既存 `pwstorage` による認証トークン管理、結果（マスク・点群・変位場・差分パッチ・色パラメータ）の非破壊履歴への取り込み | 特定モデル固有の前処理・重み構造・推論ロジックを本体へ持ち込まない |
| **閉じる層（AI エンジン）** | プロプライエタリ | 推論実行、マッティング、タイル分割/合成、自前モデル管理、学習・最適化パイプライン | 本体メモリ空間への直接リンク（必ず別プロセス IPC または HTTPS API 境界を挟む）、および独自の資格情報管理の保持 |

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
| **F3** | `mask_guided_process` | マスク駆動の古典画像処理要求 | 画像（＋任意 ROI）、1 つ以上のマスク参照、処理種別 `op`（`freq_sep_smooth`, `color_shift`, `deblemish`, `teeth_whiten` 等）＋汎用パラメータ | 処理済み ROI 画像（または差分パッチ＋適用アルファ）、または対話適用向け補助マスク | 美肌（周波数分離系平滑化）、歯・目・服の色/質感補正 |
| **F4** | `warp_field` | ランドマーク駆動の変形フィールド出力 | 画像寸法（＋任意画像/ROI）、ランドマークセット（F2 出力）、変形パラメータ（部位別強度等） | 2ch float32 相対変位場 `(dx, dy)`（正規化またはピクセル単位）＋有効マスク（重い一発処理時は変形済み ROI 画像も可） | 顔・体型・服のリシェイプ |
| **F5** | `generative_edit` | 生成系処理（インペインティング等） | 画像（＋任意 ROI）、編集対象マスク、モード（`remove`, `fill`, `bg_replace` 等）、固定 `model_version`（再現時）、シード値 `seed` | 生成済み ROI 画像＋合成用フェザーアルファ＋再現用メタデータ（`model_id`, `model_version`, `seed`） | 不要物除去、背景補完・差し替え |
| **F6** | `color_stats` | 色統計・カラーマッチ | ソース画像（＋任意参照画像またはターゲットスタイル ID）、任意マスク | 色統計量・変換パラメータ（3D LUT / 3×3 行列 / CDL / トーンカーブ等） | カラーマッチ、ルック転写、肌トーン統一 |

### 1.1 F3 / F4 の実行位置（ハイブリッド方針）
F3（マスク駆動処理）および F4（ワープ）の実行位置は **ハイブリッド方式** とする。
- **対話処理**（スライダー調整などリアルタイム応答が必要な操作）: エンジンがマスクまたは変位場 `(dx, dy)` を生成して返し、**darktable 本体側の IOP が適用**する。
- **重い一発処理**（計算負荷の高い周波数分離・大域補正・単発適用処理）: **エンジン側で画素計算まで完了**し、結果 ROI 画像（または差分パッチ）を返す。

> **パイプライン合成（任意拡張）**: 単一ジョブ内での多段実行が必要な場合は、将来的に `task_type: "pipeline"`（F1〜F6 の DAG 配列）を追加可能な拡張ポイントとして予約する（v1.x では単一タスク基本）。

---

## 2. データ形式

### 2.1 画像（`ImageBuffer`）
darktable の内部パイプライン（32bit 浮動小数点、シーン参照線形 RGB）との精度劣化・色ズレを防ぐため、以下を標準とする。

- **ピクセル形式（`pixel_format`）**:
  - ローカル実行向け（高精度）: `f32_rgba`（32-bit IEEE 754 float, interleaved RGBA, 4ch、alpha チャンネルは推論時に無視；darktable パイプラインの 4ch バッファを変換なしで渡す用途）または `f32_rgb`（32-bit IEEE 754 float, interleaved RGB, 3ch）
  - サーバー転送向け（高精度）: `f32_rgb` または `f16_rgb`（転送量半減オプション。`f32_rgba` はサーバー転送には使用しない）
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
  - バイトオーダとメモリ配置: 浮動小数点バッファ（`f32_rgba` / `f32_rgb` / `f16_rgb`、マスク `f32`、変位場 `f32` 等）のバイトオーダは **IEEE 754 little-endian** とする。配列は **packed 配列** を標準とし、`stride_bytes`（行ストライド）省略時の既定式は `stride_bytes = width * channels * bytes_per_sample`（パディングなし）とする。
  - ローカル実行: `scheme: "shm"`（共有メモリ名＋オフセット＋サイズ）または `scheme: "file"`（一時 mmap ファイルパス）。ゼロコピーに近い高速転送を実現し、JSON 内に画素データを埋め込まない。
  - サーバー実行: `scheme: "upload_id"`（事前アップロード済みオブジェクト ID）または `scheme: "https_presigned"`（署名付き URL による直接 PUT/GET）。
  - **`owner_cleanup` 責務規約**:
    - 入力側一時リソース（本体グルーが生成してエンジンへ渡す `BinaryRef`）の破棄責務は **呼び出し側（本体グルー）** が負う。
    - 出力側一時リソース（エンジンが生成して本体グルーへ返す `BinaryRef`）は `owner_cleanup` 規約に基づき、本体グルーが `GET /v1/jobs/{job_id}/result` で取り込みを完了した後に `DELETE /v1/jobs/{job_id}` を呼び出して破棄する（エンジンプロセス終了時の孤立一時ファイル回収もエンジン側の責務とする）。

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
ローカル実行・サーバー実行とも、以下の **同一 HTTP/1.1 + JSON（REST）セマンティクス** を採用する。

0. **機能・契約照会**: `GET /v1/capabilities`
   - 出力: `{ contract_versions, supported_tasks, execution_target, requires_estimate, max_payload_bytes?, supported_pixel_formats? }`
   - `requires_estimate`（boolean）: ジョブ投入前の `POST /v1/jobs/estimate` 呼び出し要否を示す。**ローカル実行は `false`（`estimate` 省略可）、サーバー実行は `true`（`estimate` 必須）** とする。
1. **見積り（ローカルは省略可・サーバー実行時は必須）**: `POST /v1/jobs/estimate`
   - 入力: タスク要求メタデータ（画像バイナリ不要、寸法・モデル ID・`model_version?`・タスク種別のみ）
   - 出力: `{ quote_id, expires_at, execution_target, estimated_credits, current_balance, currency_unit, requires_user_consent }`
2. **ジョブ投入**: `POST /v1/jobs`
   - 入力: `{ contract_version, task_type, model_id, model_version?, input, params, execution_hint, accepted_quote_id? }`
   - 出力: `{ job_id, status: "queued" | "running", poll_after_ms }`
3. **進捗照会**: `GET /v1/jobs/{job_id}`（ローカル IPC ではイベントプッシュ／SSE も可）
   - 出力: `{ job_id, status: "queued" | "running" | "succeeded" | "partial_success" | "failed" | "cancelled", progress: 0.0..1.0, stage?: string, eta_ms?, error? }`
4. **キャンセル**: `POST /v1/jobs/{job_id}/cancel`
5. **結果取得**: `GET /v1/jobs/{job_id}/result`
   - 出力: `{ job_id, contract_version, task_type, status, outputs: [...], metrics: { elapsed_ms, device, model_version, credits_charged? }, warnings?: [...] }`
6. **ジョブ・出力一時ファイル破棄**: `DELETE /v1/jobs/{job_id}`
   - 用途: 結果取り込み完了後、エンジンが保持するジョブ状態および出力一時ファイル（`owner_cleanup` 対象）を明示的に破棄する。
   - 出力: `{ job_id, deleted: true }`

### 3.2 トランスポート層の対応
| 項目 | ローカル別プロセス実行 | サーバー API 実行 |
| :--- | :--- | :--- |
| プロトコル | **HTTP/1.1 + JSON**（第一選択。gRPC / MsgPack は不採用） | **HTTP/1.1 / HTTP/2 + JSON**（TLS 1.3） |
| 接続先 | **AF_UNIX ドメインソケット**上の HTTP/1.1（Windows / Linux / macOS 共通の第一選択。Named Pipe は第一選択から外す）。`libcurl` + Python `socket` による全 OS 単一の HTTP クライアント実装を前提とする（フォールバック: `127.0.0.1` エフェメラルポート HTTP） | `https://api.<talbot-domain>/v1/...` |
| バイナリ受け渡し | `shm`（共有メモリ）または `file`（mmap 一時ファイル） | `upload_id` / `https_presigned`（圧縮 `f16` / Zstd 対応） |
| 認証・トークン保存 | プロセス起動時共有のローカルワンタイムトークン（OS 権限分離） | **パスキー（WebAuthn / FIDO2）前提**で取得したセッショントークン（`Authorization: Bearer <token>`）。トークン保存先は **darktable 既存の `pwstorage`（OS 資格情報ストア）** とし、**エンジン側には独自の資格情報管理を持たせない**。パスキー認証フロー詳細は本契約範囲外。 |
| クレジット | `estimated_credits: 0`、`requires_user_consent: false` | `POST /v1/jobs/estimate` で単価・残高・消費見積りを取得し、UI でユーザー了承後に `accepted_quote_id` を付けて実行。課金ロジック自体は範囲外。 |

---

## 4. モデル管理と本家 darktable 5.6 AI 基盤との関係

### 4.1 拡張モデルレジストリ（`GET /v1/models`）
本契約が扱うモデルメタデータは以下のフィールドを必須とする：

```json
{
  "model_id": "talbot.semantic.portrait.v1",
  "version": "1.2.0",
  "available_versions": ["1.2.0", "1.1.0", "1.0.0"],
  "min_contract_version": "1.0",
  "origin": "talbot_local",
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

- **`origin`（UI バッジ判定用の出自フィールド・必須）**:
  - `upstream_local`: 本家 darktable 5.6 ローカルモデル（インプロセス ONNX）
  - `talbot_local`: TALBOT ローカルエンジンモデル
  - `talbot_server`: TALBOT サーバー API モデル
- **旧モデルバージョンの提供前提（サーバー API）**:
  - F5（生成編集）等のキャッシュ喪失時再生成を保証するため、サーバー API は履歴に固定記録された旧 `model_version` を指定された場合も当該バージョンで実行結果を返せることを契約前提とする。
- **`license_tag` の分類**（OSS 公開境界と配布可否を明確化）：
  - `oss_redistributable`: GPL/MIT/Apache 等、OSS として再配布可能なモデル
  - `proprietary_local`: プロプライエタリだがユーザー端末へダウンロードしてローカル推論可能（再配布不可）
  - `server_only`: 重みを端末へ配布せずサーバー API 専用で提供

### 4.2 本家 darktable 5.6 AI 基盤との線引きおよび統合 UI

darktable 5.6.2 には既にインプロセス ONNX Runtime 基盤（`src/ai/backend.h`、`data/ai_models.json` の 5 モデル：`mask-object-sam21-small`, `mask-object-segnext-b2hq`, `denoise-nind`, `rawdenoise-nind`, `upscale-realplksr`）が存在する。TALBOT では実行基盤を分離しつつ、モデル一覧 UI は統合する。

| 領域 | 担当 | 理由 |
| :--- | :--- | :--- |
| 既存 5 モデル（SAM2.1 / SegNext / NIND Denoise / RawNIND / RealPLKSR）の実行・ダウンロード基盤 | **本家 darktable 5.6 基盤をそのまま維持** | 上流互換性と GPL 完結性を維持し、不要な書き換えや上流マージ時のコンフリクトを避ける。 |
| モデル一覧 UI 表示 | **本家 5.6 モデルと TALBOT エンジンを 1 つのモデル一覧に統合表示** | ユーザー体験を一本化しつつ、レジストリの `origin` フィールドに基づくバッジ（本家ローカル／TALBOT エンジン／サーバー）で出自を明確に区別する。 |
| 既存マスク取り込み機構（`dt_masks_form_t` / `raster_mask`）および `distort_hash` ベースのキャッシュ無効化 | **本家 5.6 の仕組みを再利用** | F1（意味パース）の出力マスクを darktable 標準マスクとして全 IOP モジュールから利用可能にするため。 |
| F1（多クラス意味パース）・F2（顔/体ランドマーク）・F3（マスク駆動レタッチ）・F4（ワープ）・F5（生成除去）・F6（カラーマッチ）およびサーバー実行・クレジット管理・プロプライエタリモデル | **本契約（外部エンジン層）で新規拡張** | GPL 層とプロプライエタリ層をプロセス境界で分離し、ローカル/サーバーを統一契約で扱うため。 |

---

## 5. 非破壊編集との整合（darktable 履歴・XMP への位置づけ）

エンジン出力を darktable の非破壊ワークフローに統合するルールを以下に定める。

| タスク種別 | darktable 側での保持形態 | 幾何変更（クロップ・回転・レンズ補正）時の挙動 | XMP / 本家 darktable 互換性 |
| :--- | :--- | :--- | :--- |
| **F1 意味マスク** | **二段構成**：① ランタイムは既存の `raster_masks`（ラスタマスク／オブジェクトマスク機構）へ供給し、各 IOP のマスク入力として使用。② セッション跨ぎは `cachedir` のマスクバイナリキャッシュ（`imgid`＋`distort_hash` キー）＋編集履歴の `(model_id, model_version, classes)` で再読込／再生成 | `distort_hash` 変化を検知し、キャッシュ不一致時は履歴の `(model_id, model_version, classes)` を用いて再生成または座標変換 | 既存 `raster_masks` 機構を利用し、重いマスクバイナリは `cachedir` に分離して XMP には軽量メタデータのみ保存するため影響を最小化 |
| **F2 ランドマーク** | 内部キャッシュ（`imgid` + `distort_hash` キー）および必要に応じ専用 IOP パラメータに保存 | 幾何変換行列の順変換で追従、または再検出 | 編集パラメータの補助データ扱い |
| **F3 マスク駆動処理** | ハイブリッド：対話処理はエンジン出力マスク＋強度等を本体 IOP パラメータとして履歴記録、重い一発処理はエンジン計算結果 ROI パッチ（`cachedir`）＋パラメータを保持 | 対話処理はパイプライン再評価時に即時再適用、重い一発処理は必要に応じて再計算 | 標準 IOP パラメータとして履歴保存 |
| **F4 ワープ** | ハイブリッド：対話処理はエンジン出力の変位場キャッシュ＋部位別強度を本体ワープ IOP が適用、重い一発処理はエンジン計算結果を保持 | キャッシュ無効化後、変位場を再計算してリサンプリング | 数値パラメータが正であり完全非破壊 |
| **F5 生成編集** | **ROI 差分パッチ（生成画素＋フェザーアルファ）を `cachedir` 主置きで保持**（写真フォルダ横のサイドカー方式は採らない）し、専用 IOP が非破壊合成。ジョブパラメータ（`model_id`, **固定 `model_version`**, `seed`, `mask`, `roi`）を履歴へ保存 | 幾何変更前は元のパイプライン位置で合成。**キャッシュ喪失時は履歴の固定 `model_version`＋`seed` 等で再生成**（サーバー API は旧モデルバージョンを返せる前提） | 元 RAW および写真フォルダは一切汚さない（重たい画素データは XMP に入れず `cachedir` 管理） |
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

---

## 付録 A. エンドポイント別トップレベル JSON キーと HTTP ステータスコード

### A.1 全エンドポイントのトップレベル JSON キー例

| エンドポイント | リクエスト JSON（トップレベルキー） | レスポンス JSON（トップレベルキー） |
| :--- | :--- | :--- |
| `GET /v1/capabilities` | （ボディなし） | `contract_versions`, `supported_tasks`, `execution_target`, `requires_estimate`, `supported_pixel_formats?`, `max_payload_bytes?` |
| `GET /v1/models` | （ボディなし） | `models`（§4.1 定義のモデルオブジェクト配列） |
| `POST /v1/jobs/estimate` | `contract_version`, `task_type`, `model_id`, `model_version?`, `input`（寸法・形式メタデータのみ）, `params?` | `quote_id`, `expires_at`, `execution_target`, `estimated_credits`, `current_balance`, `currency_unit`, `requires_user_consent` |
| `POST /v1/jobs` | `contract_version`, `task_type`, `model_id`, `model_version?`, `input`, `params`, `execution_hint`, `accepted_quote_id?` | `job_id`, `status`, `poll_after_ms` |
| `GET /v1/jobs/{job_id}` | （ボディなし） | `job_id`, `status`, `progress`, `stage?`, `eta_ms?`, `error?` |
| `POST /v1/jobs/{job_id}/cancel` | （ボディなし、または `{}`） | `job_id`, `status` |
| `GET /v1/jobs/{job_id}/result` | （ボディなし） | `job_id`, `contract_version`, `task_type`, `status`, `outputs`, `metrics`, `warnings?` |
| `DELETE /v1/jobs/{job_id}` | （ボディなし） | `job_id`, `deleted` |

> エラー応答時（4xx / 5xx）のトップレベルキーは全エンドポイント共通で `error`（§6.2 参照）とする。

### A.2 HTTP ステータスコード表

| ステータスコード | 意味 | 対象エンドポイント・代表的な発生条件 |
| :--- | :--- | :--- |
| **`200 OK`** | 同期処理成功 | `GET /v1/capabilities`、`GET /v1/models`、`POST /v1/jobs/estimate`、`GET /v1/jobs/{job_id}`、`POST /v1/jobs/{job_id}/cancel`、`GET /v1/jobs/{job_id}/result`、`DELETE /v1/jobs/{job_id}` の正常完了 |
| **`202 Accepted`** | 非同期ジョブ受付完了 | `POST /v1/jobs` でジョブが受理され、`queued` または `running` へ遷移した場合 |
| **`400 Bad Request`** | リクエスト不正 | 必須フィールド欠落、不正な ROI / `pixel_format` / `color_space`、`UNSUPPORTED_CONTRACT`、`MODEL_LICENSE_RESTRICTED`、サーバー実行時の `accepted_quote_id` 欠落等 |
| **`404 Not Found`** | リソース不在 | 指定した `job_id`、`model_id` / `model_version`、または `quote_id` が存在しない場合 |
| **`409 Conflict`** | 状態競合 | 完了済み・キャンセル済みジョブへの `POST /cancel`、未完了（`queued` / `running`）ジョブへの `GET /result`、期限切れ・使用済み見積り（`QUOTE_EXPIRED`）等 |
