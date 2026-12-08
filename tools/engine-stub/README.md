# TALBOT AI Engine Stub (`tools/engine-stub/`)

`docs/ENGINE-CONTRACT.md` v1.1 の最小垂直スライス（F1 `semantic_parse`・ローカル別プロセス）を検証するための試作エンジンスタブです。Python 3.13 標準ライブラリのみで動作します（Windows は Named Pipe 上の HTTP/1.1 + JSON、POSIX は Unix Domain Socket）。

## 起動方法

```powershell
py -3.13 tools\engine-stub\server.py --endpoint \\.\pipe\talbot-engine-slice
```

## darktable-cli 試作グルーからの呼び出し例

```powershell
# 正常系（見積り → 投入 → 進捗 → 結果 → ラスターマスク取り込み）
darktable-cli.exe sample.jpg out.jpg --engine-f1 \\.\pipe\talbot-engine-slice --engine-model talbot.f1.sam21.stub --engine-class hair

# エラー系（存在しないモデル ID → MODEL_NOT_INSTALLED）
darktable-cli.exe sample.jpg out.jpg --engine-f1 \\.\pipe\talbot-engine-slice --engine-model nonexistent.model --engine-class hair
```
