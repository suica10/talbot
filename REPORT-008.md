# TALBOT 作業レポート #008: ENGINE-CONTRACT v1.2 反映

- 作成日: 2026-12-08
- 対象ブランチ: `talbot/engine-contract`
- 対象ファイル: `docs/ENGINE-CONTRACT.md`（`v1.1` → `v1.2`）
- ステータス: **完了**（文書改訂のみ・コード実装なし）

---

## 1. 反映した決定と該当章

| # | 決定内容 | 反映先セクション |
| :---: | :--- | :--- |
| 1 | Windows ローカル IPC の第一選択を **AF_UNIX ドメインソケット** へ変更（Named Pipe を第一選択から外す）。`libcurl` + Python `socket` による全 OS 単一 HTTP クライアント実装を前提とする（#004 決定 1 の改訂） | 改訂履歴、`§3.2 トランスポート層の対応`（接続先） |
| 2 | `BinaryRef` に IEEE 754 little-endian・packed 配列（`stride_bytes` 省略時の既定式 `width * channels * bytes_per_sample`）を明記。`DELETE /v1/jobs/{job_id}`（出力一時ファイル破棄）を追加し、`owner_cleanup` 責務規約を併記 | `§2.1 画像（ImageBuffer）`（バイナリ受け渡し / `owner_cleanup`）、`§3.1 共通の非同期ジョブモデル`（項目 6）、`付録 A` |
| 3 | ローカル実行向けに `f32_rgba`（4ch interleaved、alpha 無視）を `pixel_format` 候補へ追加（サーバー転送は `f32_rgb` / `f16_rgb` のまま） | `§2.1 画像（ImageBuffer）`（ピクセル形式） |
| 4 | 全エンドポイントのトップレベル JSON キー例と HTTP ステータスコード表（`200`/`202`/`400`/`404`/`409`）を付録として追加・固定 | `付録 A. エンドポイント別トップレベル JSON キーと HTTP ステータスコード`（`A.1`, `A.2`） |
| 5 | `GET /v1/capabilities` に `requires_estimate` を追加。ローカル実行は `estimate` 省略可（`false`）、サーバー実行は必須（`true`）と明記 | `§3.1 共通の非同期ジョブモデル`（項目 0, 1）、`付録 A` |
| 6 | §5 の F1 行に永続化の二段構成を明記（ランタイムは `raster_masks` へ供給、セッション跨ぎは `cachedir` のマスクバイナリキャッシュ（`imgid`＋`distort_hash` キー）＋履歴の `(model_id, model_version, classes)` で再読込／再生成） | `§5. 非破壊編集との整合`（`F1 意味マスク` 行） |

---

## 2. v1.1 からの矛盾修正箇所一覧

1. **ヘッダ・改訂履歴（`docs/ENGINE-CONTRACT.md` 冒頭）**
   - バージョン表記を `v1.1` → `v1.2` に更新し、改訂履歴に決定 6 件を追記。
   - 指示書 #004 決定 1（Named Pipe 第一選択）が本改訂（#008 決定 1）によって改訂された旨を改訂履歴に明記。
2. **`§3.2 トランスポート層の対応`（接続先）**
   - v1.1 の「`Windows Named Pipe (\\.\pipe\talbot-engine-<uid>) / Unix Domain Socket 上の HTTP/1.1`」が **決定 1** と矛盾するため、「`**AF_UNIX ドメインソケット**上の HTTP/1.1（Windows / Linux / macOS 共通の第一選択。Named Pipe は第一選択から外す）。`libcurl` + Python `socket` による全 OS 単一の HTTP クライアント実装を前提とする`」へ修正。
3. **`§3.1 共通の非同期ジョブモデル`（項目 1: `POST /v1/jobs/estimate`）**
   - v1.1 の「`見積り（任意・サーバー実行時は推奨）`」が **決定 5**（サーバー実行時は必須）と矛盾するため、「`見積り（ローカルは省略可・サーバー実行時は必須）`」へ修正し、項目 0 として `GET /v1/capabilities`（`requires_estimate` 含む）を明記。
4. **`§2.1 画像（ImageBuffer）`（ピクセル形式 / バイナリ受け渡し）**
   - v1.1 では `f32_rgb` / `f16_rgb` / `u8_srgb` / `u16_rgb` のみ記載されていた箇所に、ローカル実行向けの `f32_rgba`（4ch interleaved、alpha 無視）を追加し、サーバー転送は `f32_rgb` / `f16_rgb` のままであることを明記（**決定 3**）。
   - `BinaryRef` のエンディアン・配列配置・`owner_cleanup` 責務規約を追記（**決定 2**）。
5. **`§5. 非破壊編集との整合`（F1 意味マスク行）**
   - v1.1 ではランタイムの `ラスタマスク / オブジェクトマスク機構` のみ記載されていた箇所を、ランタイム（`raster_masks`）とセッション跨ぎ（`cachedir` の `imgid`＋`distort_hash` キーによるマスクバイナリキャッシュ＋履歴の `(model_id, model_version, classes)`）の二段構成へ更新（**決定 6**）。

---

## 3. 新たな疑問点

- 特になし（指示書 #008 の決定 6 件のみで完結して反映可能であった）。
