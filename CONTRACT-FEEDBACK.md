# CONTRACT-FEEDBACK: `docs/ENGINE-CONTRACT.md` v1.1 垂直スライス試作からのフィードバック

- 作成日: 2026-12-08
- 対象契約: `docs/ENGINE-CONTRACT.md` v1.1
- 検証ブランチ: `talbot/engine-slice`（F1 `semantic_parse`・ローカル別プロセス・Windows Named Pipe HTTP/1.1 + JSON）
- 性質: 実装して初めて判明した曖昧さ・不足・過剰の列挙と実装側の推奨案（**最終決定は Muse / ユーザー側で行う**）

---

## 1. Windows Named Pipe 上の HTTP/1.1 と `libcurl` 非互換（重要）

- **該当章**: §3.2（トランスポート層の対応）
- **区分**: 実装上のギャップ / 曖昧さ
- **判明した事実**:
  - `libcurl` の `CURLOPT_UNIX_SOCKET_PATH` は POSIX の Unix Domain Socket および Windows 10 1803+ の `AF_UNIX` ソケットは扱えるが、**Windows Named Pipe（`\\.\pipe\...`）上の HTTP/1.1 にはネイティブ対応していない**。
  - 今回の試作では C 側（darktable）で Win32 `CreateFileA`＋自作 HTTP/1.1 フレーミング、Python 側で `ctypes` Win32 Named Pipe API を自前実装する必要が生じ、サーバー API 用の `libcurl` クライアント実装と共有できなかった。
- **実装側の推奨案**:
  - **案 A（推奨）**: Windows 側ローカル IPC の第一選択を **Windows `AF_UNIX` ドメインソケット**（Windows 10 1803+ / Windows 11 標準対応）に変更し、`libcurl`（`CURLOPT_UNIX_SOCKET_PATH`）と Python `socket.AF_UNIX` で Linux/macOS/Windows 共通の単一 HTTP クライアント実装にする。
  - **案 B**: Named Pipe を維持する場合は、契約 §3.2 に「ローカル Named Pipe 上では `Content-Length` 必須・`Connection: close`・chunked transfer encoding 不使用」の HTTP/1.1 サブセット制約を明記する。

---

## 2. `BinaryRef(scheme="file")` のバイナリレイアウト・所有権（削除責務）が未定義

- **該当章**: §2.1（画像 `ImageBuffer`）、§2.2（マスク `MaskBuffer`）
- **区分**: 仕様不足
- **判明した事実**:
  - 生バイナリファイル（`f32_rgb` / `f32` マスク）について、**エンディアン（little-endian か）**・**行ストライド（packed かパディングありか）** が契約に明記されていない。
  - さらに重要な点として、エンジンが生成した出力マスクファイル（`BinaryRef(scheme="file")`）を**誰がいつ削除するか（本体グルーが読込後に消すのか、エンジンが TTL で GC するのか、明示的 `DELETE` API で破棄するのか）** が未定義であり、試作では出力ファイルが一時ディレクトリに残留する設計ギャップが生じた。
- **実装側の推奨案**:
  - §2.1 / §2.2 に「IEEE 754 little-endian、packed 配列（`stride_bytes` 省略時は `width * channels * sizeof(elem)`）」を明記する。
  - リソース解放のため `DELETE /v1/jobs/{job_id}`（出力一時ファイル破棄）を追加するか、`BinaryRef` に `owner_cleanup: "client" | "engine_ttl"` の責務規約を明記する。

---

## 3. darktable 内部バッファ（4ch RGBA float）と `f32_rgb`（3ch）の変換コストおよび色空間抽出点

- **該当章**: §2.1（画像 `ImageBuffer`）
- **区分**: パフォーマンス上の懸念 / 仕様不足
- **判明した事実**:
  - darktable の `DT_MIPMAP_FULL` やパイプライン内部バッファは **4ch float（RGBA / 16 byte/pixel）** が基本であり、契約標準の `f32_rgb`（3ch）へ詰め替える CPU コピーが毎回発生する（100MP 級では約 1.6 GB 読込＋1.2 GB 書出の追加コスト）。
  - また、`DT_MIPMAP_FULL` 直後のバッファは入力色空間であり、`linear_rec2020` を保証するには `colorin` 通過後のワーキングプロファイル空間から取り出す必要がある。
- **実装側の推奨案**:
  - `pixel_format` の候補に `f32_rgba`（4ch interleaved、alpha 無視）を追加し、ローカル実行時は darktable 内部バッファをそのまま書き出し（または共有メモリへ直接コピー）できるようにする。

---

## 4. 各エンドポイントの JSON スキーマ詳細と HTTP ステータスコードが未固定

- **該当章**: §3.1（共通の非同期ジョブモデル）、§4.1（モデルレジストリ）、§6.1（ハンドシェイク）
- **区分**: 曖昧さ
- **判明した事実**:
  - `POST /v1/jobs/estimate` のリクエスト JSON について「寸法・モデル ID・`model_version?`・タスク種別のみ」と散文記載のみで、`width`/`height` 直置きか `full_size: { width, height }` かが実装者判断になった。
  - `GET /v1/models` が配列直返し `[...]` か `{ "models": [...] }` か、`GET /v1/capabilities` の必須キー名が未定義だった。
  - `POST /v1/jobs` の正常ステータス（`200` vs `202 Accepted`）や、未完了ジョブへの `GET /v1/jobs/{id}/result` 時のステータス（`409 Conflict` vs `202`）が未定義だった。
- **実装側の推奨案**:
  - §3.1 / §4.1 / §6.1 に、全エンドポイントのトップレベル JSON キー例と HTTP ステータスコード表（`200` / `202` / `400` / `404` / `409`）を付録または表形式で固定する。

---

## 5. ローカル実行時の `POST /v1/jobs/estimate` 呼び出しの過剰性

- **該当章**: §3.1・§3.2（見積りフック）
- **区分**: 過剰（レイテンシ観点）
- **判明した事実**:
  - ローカル実行でも契約検証のため毎回 `estimate`（`estimated_credits=0`, `requires_user_consent=false`）→ `jobs` を踏むと、対話的なマスク操作で IPC 往復が増える。
  - 一方、存在しない `model_id` を画像書き出し前・ジョブ投入前に早期エラー（`MODEL_NOT_INSTALLED`）として弾ける副次メリットも確認できた。
- **実装側の推奨案**:
  - `GET /v1/capabilities` に `requires_estimate: false`（ローカル）/ `true`（サーバー）を持たせ、ローカル実行時は `estimate` 省略を許容（サーバー実行時のみ必須）とする運用を明記する。

---

## 6. F1 マスクの darktable `raster_masks` 取り込みと永続化モデルの乖離

- **該当章**: §5（非破壊編集との整合）
- **区分**: 仕様不足
- **判明した事実**:
  - darktable の `piece->raster_masks`（`dt_iop_piece_set_raster`）は **パイプライン評価中の一時メモリハッシュテーブル** であり、セッション終了後に XMP / DB へ自動保存される仕組みではない。
  - 試作では `BLEND_RASTER_ID` への取り込み自体は最小コードで成立したが、darktable 再起動後やエクスポート時に同じ F1 マスクを再利用するには、永続キャッシュ（`cachedir`）と履歴パラメータの設計が別途必要になる。
- **実装側の推奨案**:
  - §5 の F1 行に、F5 と同様に「ランタイムは `raster_masks` へ供給し、セッション跨ぎは `cachedir` のマスクバイナリキャッシュ（`imgid`＋`distort_hash` キー）＋履歴の `(model_id, model_version, classes)` で再読込／再生成する」二段構成を明記する。
