# REPORT-002: 改称の実施（表示名のみ：darktable → TALBOT）

- 作成日: 2026-12-08
- ブランチ: `talbot/rename-display`（ベース: `talbot/5.6.2-base`）
- 準拠計画: `RENAME-PLAN.md`

---

## 1. 実施内容

`RENAME-PLAN.md` の方針に従い、`CMAKE_PROJECT_NAME` / `PACKAGE_NAME`（`"darktable"`）を一切変更せず、表示名専用定数 **`APP_DISPLAY_NAME "TALBOT"`** を新設してユーザー向けの表示名のみを差し替えた。

- **互換性維持項目（無変更）**:
  - 実行ファイル名（`darktable.exe`, `darktable-cli.exe` 等）、Windows `InternalName` / `OriginalFilename`
  - 設定ディレクトリ（`darktable`）・キャッシュディレクトリ・`library.db` / `data.db`・`darktablerc`・XMP 名前空間（`darktable:*`）
  - `PACKAGE_NAME`（libsecret の `"magic"` キー等）・`g_set_prgname("org.darktable.darktable")`・desktop-id / appdata `<id>`
  - ライセンス（GPL-3.0-or-later）・上流著作権表示・`LICENSE`・`AUTHORS`・`darktable_authors.h`

---

## 2. 変更ファイル一覧（全 17 ファイル）

| ファイルパス | 変更前（表示文字列 / 設定） | 変更後 |
| :--- | :--- | :--- |
| `CMakeLists.txt` | （なし） | `set(APP_DISPLAY_NAME "TALBOT")` を追加（`project(darktable ...)` は維持） |
| `src/config.cmake.h` | `#define PACKAGE_NAME "@CMAKE_PROJECT_NAME@"` のみ | `#define APP_DISPLAY_NAME "@APP_DISPLAY_NAME@"` を追加（`PACKAGE_NAME` は維持） |
| `src/gui/gtk.c` | メインタイトル `"darktable"`、ヘッダーバー `"darktable"`、終了時 `_("closing darktable...")`、macOS 復帰時 `"darktable"` / `_("darktable - darkroom preview")` | `APP_DISPLAY_NAME`、`_("closing TALBOT...")`、`_("TALBOT - darkroom preview")` |
| `src/views/darkroom.c` | `_("darktable - darkroom preview")` | `_("TALBOT - darkroom preview")` |
| `src/views/view.c` | `_("darktable - accels window")` | `_("TALBOT - accels window")` |
| `src/gui/welcome.c` | `_("Welcome to darktable!")` | `_("Welcome to TALBOT!")` |
| `src/gui/about.c` | `gtk_about_dialog_set_program_name(..., PACKAGE_NAME)` | `gtk_about_dialog_set_program_name(..., APP_DISPLAY_NAME)`（著作権・著作者は維持） |
| `src/gui/splash.c` | フォールバック `gtk_label_new("darktable")` | `gtk_label_new(APP_DISPLAY_NAME)`（コピーライト維持） |
| `src/libs/tools/darktable.c` | フォールバック `pango_layout_set_text(layout, PACKAGE_NAME, -1)` | `pango_layout_set_text(layout, APP_DISPLAY_NAME, -1)` |
| `data/pixmaps/dt_text.svg` | パス化された `"darktable"` ワードマーク | テキストベースの簡易 `"TALBOT"` ワードマーク（ファイル名・寸法・色 `#b2b2b2` 維持） |
| `data/pixmaps/darktable.svg` | パス化された `"darktable"` ワードマーク | テキストベースの簡易 `"TALBOT"` ワードマーク（ファイル名・寸法・色 `#ffffff` 維持） |
| `src/win/darktable.rc.in` | `FileDescription`: `"darktable photo workflow software"`, `ProductName`: `"darktable"` | `FileDescription`: `"TALBOT photo workflow software"`, `ProductName`: `"TALBOT"`（`InternalName`/`OriginalFilename` は維持） |
| `packaging/windows/darktable.iss.in` | `AppName`/`AppVerName`/`DefaultGroupName`/ショートカット名に `{#MyAppName}`、右クリック `"Import folder into darktable"` / `"Import into darktable"` | `MyAppDisplayName "TALBOT"` を新設し表示名・ショートカット・右クリック文言（`"Import folder into TALBOT"` / `"Import into TALBOT"`）のみ差し替え（`AppId`・`MyAppExeName`・`App Paths`・`OpenWithList` は維持） |
| `cmake/darktable-packaging.cmake` | `CPACK_NSIS_DISPLAY_NAME "darktable"`, `DTApplication DISPLAY_NAME "darktable main application"` | `"TALBOT"`, `"TALBOT main application"` |
| `data/org.darktable.darktable.desktop.in` | `Name=Darktable`, `X-GNOME-FullName=Darktable Photo Workflow Software` | `Name=TALBOT`, `X-GNOME-FullName=TALBOT Photo Workflow Software`（`Exec`/`MimeType`/`StartupWMClass` は維持） |
| `packaging/macosx/Info.plist` | `CFBundleName`: `darktable` | `CFBundleDisplayName`: `TALBOT`, `CFBundleName`: `TALBOT`（`CFBundleExecutable` / `CFBundleIdentifier` は維持） |
| `README.md` | `darktable` ヘッダー・概要 | `TALBOT` ヘッダー、darktable (`release-5.6.2`) フォークである旨と上流への謝辞を明記 |

---

## 3. 検証結果

| 検証項目 | 結果 | 詳細 |
| :--- | :--- | :--- |
| Release ビルド＋インストール | **OK** | MSYS2 UCRT64 / Ninja / Release (`-DUSE_AI=ON`) 全 571 再ビルドターゲット成功（所要 `6m30.6s`）、`/opt/darktable` へ正常インストール。 |
| ウィンドウタイトル表示 | **OK** | 実プロセス起動後 Win32 `EnumWindows` で `[VIS] TALBOT`（メインウィンドウ）および `[VIS] Welcome to TALBOT!`（ウェルカム画面）を確認。`[HID] org.darktable.darktable`（`prgname`）も維持。 |
| About ダイアログ | **OK（コード＋ビルド確認）** | `src/gui/about.c` が `APP_DISPLAY_NAME`（`"TALBOT"`）を `gtk_about_dialog_set_program_name` へ渡す形でコンパイル・リンク済み（ヘッドレス検証のためダイアログクリック操作の目視確認は未実施）。 |
| Windows EXE メタデータ | **OK** | `darktable.exe` の `VersionInfo` にて `ProductName: TALBOT`、`FileDescription: TALBOT photo workflow software`、`InternalName: darktable`、`OriginalFilename: darktable.exe` を確認。 |
| ワードマーク SVG | **OK** | インストール先 `share/darktable/pixmaps/{dt_text.svg,darktable.svg}` が `TALBOT` テキスト SVG として配置済み。 |
| 既存 `darktable` 設定ディレクトリ互換 | **OK** | 改称前の 5.6.2 で生成した `data.db` / `library.db` を含む設定ディレクトリを指定して起動し、エラーゼロ（stderr 空）で正常起動を確認。 |
| `darktable-cli --version` | **OK** | `darktable 5.6.2+2~g50d7908e8f-dirty` を応答（`RENAME-PLAN.md` §4 の方針どおり、GIMP・外部スクリプト互換のため CLI バージョン先頭文字列 `"darktable "` は変更せず維持）。 |

---

## 4. 計画（`RENAME-PLAN.md`）から外れた点とその理由

1. **ワードマーク SVG（`dt_text.svg` / `darktable.svg`）の新規作成差し替え**:
   - 原本 2 ファイルはいずれも Inkscape でパス化（`<path>`）されておりテキスト編集不可だったため、指示書 #002 §2-2 の指示どおり、元の寸法・色・ファイル名を維持した `<text>` ベースの簡易 `"TALBOT"` SVG を新規作成して差し替えた。
2. **Inno Setup の Quick Launch 行のバグ修正（軽微）**:
   - `packaging/windows/darktable.iss.in` L198 はもともと `Filename: "{app}\bin\{#MyAppName}"` と書かれていたため、表示名分離と併せて `{#MyAppExeName}`（`darktable.exe`）を明示参照するよう整えた。
3. **ヘッダーバータイトル（`src/gui/gtk.c` L1947）の追加差し替え**:
   - `RENAME-PLAN.md` 調査時に漏れていた `gtk_header_bar_set_title(GTK_HEADER_BAR(header_bar), "darktable")` も発見したため、`APP_DISPLAY_NAME` へ揃えた。

---

## 5. 未実施・未解決事項

- **翻訳ファイル（`po/*.po`）の更新**: 今回変更した 4 つの gettext 文字列（`closing TALBOT...`, `TALBOT - darkroom preview`, `TALBOT - accels window`, `Welcome to TALBOT!`）は既存 `.po` に未登録のため英語表示となる（方針どおり最小限に抑え、翻訳一括更新は未実施）。
- **`data/org.darktable.darktable.appdata.xml.in` の `<id>` 等の配布識別子**: 指示書 #002 §3 の指示どおり今回は未変更。
- **独自デザインのアプリアイコン・正式ワードマーク**: 現在はテキストベースの簡易 SVG。ブランドデザイン確定後に差し替え予定。
- **About ダイアログの GUI 目視確認**: 実環境でのクリック確認はユーザー側での確認を推奨。
