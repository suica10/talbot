# REPORT-007: エンジン最小垂直スライス試作（契約 v1.1 の検証）

- 作成日: 2026-12-08
- ブランチ: `talbot/engine-slice`（ベース: `talbot/engine-contract`）
- 種別: プロトタイプ（契約 v1.1 の妥当性検証のみ。W2 本実装への流用前提なし、GUI 統合なし、サーバー API / クレジット実装なし）

---

## 1. 実施内容

`docs/ENGINE-CONTRACT.md` v1.1 の最小垂直スライス（F1 `semantic_parse`・ローカル別プロセス・Windows Named Pipe 上の HTTP/1.1 + JSON）を試作し、`darktable-cli` からエンジンスタブへの実通信とラスターマスク取り込みを一巡検証した。

### 成果物一覧
1. **エンジン側スタブ**（Python 3.13 標準ライブラリのみ・外部パッケージ不要）:
   - `tools/engine-stub/server.py`: Windows Named Pipe（`ctypes` Win32 API、POSIX では Unix Domain Socket）上で HTTP/1.1 + JSON サーバを実装。`GET /v1/capabilities`、`GET /v1/models`（`origin: "talbot_local"` 含む）、`POST /v1/jobs/estimate`（ローカル `estimated_credits: 0` / `requires_user_consent: false`）、`POST /v1/jobs`、`GET /v1/jobs/{id}`、`POST /v1/jobs/{id}/cancel`、`GET /v1/jobs/{id}/result`、および契約エラー形式（`MODEL_NOT_INSTALLED`, `UNSUPPORTED_CONTRACT`, `INVALID_INPUT`）を実装。マスク生成は ONNX 重み未配置時のフォールバックとして画像中央のフェザー付き矩形 `f32` マスク（`[0.0, 1.0]`）を `BinaryRef(scheme="file")` 経由で返却。
   - `tools/engine-stub/README.md`: 起動・検証コマンド例。
2. **本体側グルー試作**（`talbot/engine-slice` ブランチ内の最小変更）:
   - `src/common/ai_engine_slice.h` / `src/common/ai_engine_slice.c`（新規）: darktable の `DT_MIPMAP_FULL` から画像を取得し `f32_rgb` 一時ファイル（`BinaryRef(scheme="file")`）を書き出し、Named Pipe 上の HTTP/1.1 + JSON で見積り→投入→進捗照会→結果取得を行い、返却された `f32` マスクを `dt_alloc_align_float` で確保して darktable の `raster_masks` ハッシュテーブル（`BLEND_RASTER_ID`）へ取り込む試作クライアント。
   - `src/CMakeLists.txt`（+2 行）: `common/ai_engine_slice.c` を `SOURCES` に追加。
   - `src/cli/main.c`（+31 行）: `--engine-f1 <endpoint>` / `--engine-model <id>` / `--engine-class <class>` の検証用 CLI オプションを追加（GUI 変更なし、ライセンス・著作権表示変更なし）。
3. **契約フィードバック**:
   - `CONTRACT-FEEDBACK.md`: 実装して初めて判明した契約 v1.1 の課題 6 件を章番号・推奨案つきで整理。

---

## 2. 検証結果

`darktable-cli.exe` を差分ビルド・インストール（`-Werror` 下で警告・エラー 0 件）し、同梱サンプル JPEG（`share/darktable/style/image-1.jpg`、450×338、実写真なし・外部送信なし）で Windows Named Pipe（`\\.\pipe\talbot-engine-slice-test`）越しに 2 テストを実行した。

| テスト | 内容 | 結果 | 主な出力 |
| :--- | :--- | :--- | :--- |
| **TEST 1（正常系）** | 見積り → 投入 → 進捗照会 → 結果取得 → ラスターマスク取り込み | **PASS (`ExitCode=0`)** | `BinaryRef: 450x338 f32_rgb (1825200 bytes)`、`origin=talbot_local`、`estimate OK: quote_id=q_6540caf9ae56 estimated_credits=0 requires_user_consent=false`、`job succeeded (progress=1.00)`、`raster_mask ingested OK: 450x338 (BLEND_RASTER_ID=0) min=0.000 max=1.000 mean=0.225 nonzero=25.0%` |
| **TEST 2（エラー系）** | 存在しないモデル ID（`nonexistent.model.v99`）を指定 | **PASS (`ExitCode=1`)** | `POST /v1/jobs/estimate failed (HTTP 404)`、`contract_error: code=MODEL_NOT_INSTALLED category=model retryable=true` |

---

## 3. 契約フィードバック（`CONTRACT-FEEDBACK.md`）の要約

1. **§3.2 Windows Named Pipe と `libcurl` の非互換**: `libcurl` は Named Pipe 上の HTTP/1.1 に未対応のため C 側クライアントがサーバー API 実装と共有できない。Windows `AF_UNIX` ソケットへの変更、または Named Pipe 用 HTTP サブセット制約の明記を推奨。
2. **§2.1 / §2.2 `BinaryRef(scheme="file")` のレイアウトと削除責務未定義**: エンディアン・packed ストライド規約、および出力一時ファイルの削除責務（`DELETE /v1/jobs/{id}` 等）の明記を推奨。
3. **§2.1 `f32_rgba` 許容の検討**: darktable 内部バッファ（4ch RGBA float）から 3ch `f32_rgb` への詰め替えコピーを省くため、ローカル向け `f32_rgba` 許容を推奨。
4. **§3.1 / §4.1 / §6.1 JSON スキーマ・HTTP ステータスコードの固定**: `estimate` リクエスト形式、`models` のトップレベルラップ形式、`202` / `409` 等のステータスコード表の明記を推奨。
5. **§3.1 ローカル実行時の `estimate` 省略パス**: `capabilities.requires_estimate` によりローカル対話操作での余分な IPC 往復を省略可能にすることを推奨。
6. **§5 F1 マスクの永続化モデル**: `piece->raster_masks` はランタイム一時メモリのため、セッション跨ぎは `cachedir`＋`distort_hash` による二段保持を §5 に明記することを推奨。
