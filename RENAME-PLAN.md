# TALBOT 改称計画書（darktable → TALBOT）

- 作成日: 2026-12-08
- 対象ベース: `release-5.6.2`（ブランチ `talbot/5.6.2-base`）
- ステータス: **計画のみ（未実施）**

## 0. 基本方針

- **原則「表示名のみ」を TALBOT へ改称する。**
- 既存 darktable ユーザーの資産（ライブラリ DB、設定ファイル、XMP サイドカー、外部ツール連携、スクリプト）との後方互換性を維持するため、実行ファイル名・設定/キャッシュディレクトリ・DB 形式・XMP 名前空間・パッケージ内部識別子は変更しない。
- **ライセンス（GPL-3.0-or-later）および上流 darktable 開発者の著作権表示・`LICENSE`・`AUTHORS` は一切変更・削除しない。**
- `CMAKE_PROJECT_NAME` / `PACKAGE_NAME` を直接 `"TALBOT"` に変更すると内部識別子・キーリング・インストールパスへ波及するため、**表示名専用の定数（例: `APP_DISPLAY_NAME "TALBOT"`）を新設して段階的に差し替える**設計とする。

---

## 1. 表示名が現れる箇所の一覧

### 1.1 GUI ウィンドウタイトル・ダイアログ・トップバー

| カテゴリ | ファイルパス | 該当箇所 / 内容 | 備考 |
| :--- | :--- | :--- | :--- |
| メインウィンドウタイトル | `src/gui/gtk.c` (L1961, L192–196) | `gtk_window_set_title(GTK_WINDOW(widget), "darktable");`（macOS フルスクリーン復帰時 L194 も含む） | 最も目立つ表示名 |
| 終了ダイアログタイトル | `src/gui/gtk.c` (L1035) | `_("closing darktable...")` | gettext 対象 |
| ダークルーム 2nd プレビュー | `src/views/darkroom.c` (L4989), `src/gui/gtk.c` (L195) | `_("darktable - darkroom preview")` | gettext 対象 |
| ショートカット一覧ウィンドウ | `src/views/view.c` (L1612) | `_("darktable - accels window")` | gettext 対象 |
| ウェルカム画面タイトル | `src/gui/welcome.c` (L669) | `_("Welcome to darktable!")` | 本文内にも darktable 表記あり |
| LUT ツールウィンドウ | `src/chart/main.c` (L1689) | `"darktable LUT tool"` | `darktable-chart` 補助ツール |
| About ダイアログ | `src/gui/about.c` (L32, L40, L45–48) | `gtk_about_dialog_set_program_name(..., PACKAGE_NAME)`、Web サイト URL、ロゴアイコン名 | `PACKAGE_NAME` 直参照を `APP_DISPLAY_NAME` へ分離。著作権表示（L34–36）と `darktable_authors.h` は維持 |
| スプラッシュ画面 | `src/gui/splash.c` (L72–92, L130) | `pixmaps/darktable.svg` 読み込み・フォールバック文字列 `"darktable"` | ワードマーク SVG の差し替えまたはフォールバック文字列変更。コピーライト（L130）は維持 |
| 左上トップバーロゴ | `src/libs/tools/darktable.c` (L64, L171, L251) | `dt_util_get_logo_text()`（`dt_text.svg` 描画）、フォールバック `PACKAGE_NAME`、モジュール表示名 `_("darktable")` | `src/common/utility.c` (L593–596) で `dt_text.svg` をロード |

### 1.2 グラフィック・ロゴ資産（表示用）

| カテゴリ | ファイルパス | 内容 |
| :--- | :--- | :--- |
| トップバー用ワードマーク SVG | `data/pixmaps/dt_text.svg` | 左上ヘッダーに描画される "darktable" 文字ロゴ |
| スプラッシュ用ワードマーク SVG | `data/pixmaps/darktable.svg` | スプラッシュ画面に描画される文字ロゴ |
| アプリアイコン各種 | `data/pixmaps/{16x16,22x22,24x24,32x32,48x48,64x64,256x256}/darktable.png`, `data/pixmaps/scalable/darktable*.svg`, `data/pixmaps/idbutton*.{svg,png}`, `data/pixmaps/dt_logo_128x128.ico`, `packaging/macosx/Icons.icns` | 独自ロゴを採用する場合のみ差し替え（ファイル名自体は互換性のため維持可能） |

### 1.3 OS 統合・インストーラ・パッケージメタデータ

| プラットフォーム | ファイルパス | 表示名箇所 | 注意点 |
| :--- | :--- | :--- | :--- |
| Windows EXE メタデータ | `src/win/darktable.rc.in` (L24–31) | `FileDescription`, `ProductName`, `CompanyName` | `InternalName` / `OriginalFilename` (`darktable.exe`) は変えない |
| Windows Inno Setup | `packaging/windows/darktable.iss.in` (L2, L9–10, L20, L26, L55, L70, L124, L138, L194–198, L202, L274) | `MyAppName`, `AppName`, `AppVerName`, スタートメニュー/ショートカット名、右クリックメニュー表示文言 (`Import into darktable` 等) | `MyAppExeName` (`darktable.exe`), `MyAppCliExeName` (`darktable-cli.exe`), `App Paths` / `OpenWithList` の実行ファイル名は維持。既存 darktable と共存させる場合は `AppId`・`DefaultDirName`・レジストリキーの衝突方針を別途決定 |
| Windows NSIS / CPack | `cmake/darktable-packaging.cmake` (L3–5, L83–85, L118), `cmake/modules/NSIS.template.in` (L34, L746, L923) | `CPACK_NSIS_DISPLAY_NAME`, `CPACK_PACKAGE_DESCRIPTION_SUMMARY`, `CPACK_ADD_COMPONENT(... DISPLAY_NAME ...)` | `CPACK_PACKAGE_NAME` / 実行ファイル登録 (`App Paths`, `OpenWithList`) は維持 |
| Linux Desktop Entry | `data/org.darktable.darktable.desktop.in` (L2, L6) | `Name=Darktable`, `X-GNOME-FullName=Darktable Photo Workflow Software` | `Exec`, `TryExec`, `MimeType`, `StartupWMClass`, ファイル名（desktop-id）は原則維持 |
| Linux AppStream / Metainfo | `data/org.darktable.darktable.appdata.xml.in` (L6, L13–25, L88–90) | `<name>`, `<description>`, `<url>` | `<id>` (`org.darktable.darktable`) や `<launchable>` は Flathub / 既存デスクトップ統合と連動するため、フォーク配布形態確定後に慎重判断 |
| macOS App Bundle | `packaging/macosx/Info.plist` (L15–16) | `CFBundleName`（または `CFBundleDisplayName` 追加） | `CFBundleExecutable` (`darktable`) は維持 |
| Linux 各ディストリ向け | `packaging/opensuse/darktable.spec`, `packaging/nix/flake.nix`, `packaging/Solaris_11/darktable-manifest.pkg5.base`, `packaging/AppImage/AppRun` | パッケージ Summary / Description 等 | 実際に配布対象とするプラットフォームのみ更新 |

### 1.4 CLI 表示・ドキュメント・翻訳

| カテゴリ | ファイルパス | 内容 |
| :--- | :--- | :--- |
| CLI ヘルプ・バージョン表示 | `src/cli/main.c` (L64–75, L264) | `--help` / `--version` のバナー表示（スクリプトが `darktable <ver>` をパースしている可能性があるため変更要否は要注意。L264 のコピーライトは維持） |
| リポジトリ README | `README.md` | プロジェクト名・フォークである旨の説明・上流への謝辞 |
| man ページ / ドキュメント | `doc/man/darktable*.pod`, `doc/README.md`, `doc/NEWS`, `packaging/windows/README.md` 等 | 利用者向けドキュメント（コマンド名自体は `darktable` / `darktable-cli` のまま記載） |
| 多言語翻訳ファイル | `po/*.po`, `po/darktable.pot`（20 言語以上、各ファイル約 1,500–1,700 行に `darktable` を含む） | `msgid` を変えると未翻訳化する。表示名変更を最小限の UI 文字列に絞れば翻訳コストを抑えられる |

---

## 2. 変えてはいけないもの一覧と理由

本家 darktable との完全なデータ・設定・ワークフロー互換性を守るため、以下は**変更禁止**とする。

| 対象 | 定義場所（主なファイル） | 変えてはいけない理由 |
| :--- | :--- | :--- |
| **実行ファイル名** (`darktable`, `darktable-cli`, `darktable-chart`, `darktable-cltest`, `darktable-cmstest`, `darktable-generate-cache`, `darktable-rs-identify`) | `src/CMakeLists.txt`, `src/cli/CMakeLists.txt`, `src/chart/CMakeLists.txt`, `src/cltest/CMakeLists.txt`, `src/cmstest/CMakeLists.txt`, `src/generate-cache/CMakeLists.txt` | GIMP の RAW ローダ連携（Windows `App Paths\darktable.exe` 参照）、既存バッチ処理・Lua スクリプト・ベンチマーク手順が `darktable` / `darktable-cli` を前提としているため。 |
| **設定ディレクトリ** (`~/.config/darktable`, Windows `%LOCALAPPDATA%\darktable`) | `src/common/file_location.c` (L194: `g_build_filename(g_get_user_config_dir(), "darktable", NULL)`) | 既存ユーザーの設定・スタイル・プリセット・ショートカット・ワークスペースをそのまま引き継ぐため。 |
| **キャッシュディレクトリ** (`~/.cache/darktable`, Windows `%LOCALAPPDATA%\Microsoft\Windows\INetCache` / `darktable`) | `src/common/file_location.c` (L208: `g_build_filename(g_get_user_cache_dir(), "darktable", NULL)`) | 既存サムネイルキャッシュ（mipmaps）と OpenCL コンパイル済みカーネルキャッシュを再利用し、初回起動・閲覧の再構築コストを避けるため。 |
| **ライブラリ DB・データ DB の形式とファイル名** (`library.db`, `data.db`, `.lock` ファイル、スキーマバージョン) | `src/common/database.c` (L3843, L3896, L4291, L4313, L4940–4945) | 写真カタログ・タグ・プリセット・スタイル・履歴の資産が壊れる／本家 darktable と往復できなくなるため。 |
| **設定ファイル名・キー体系** (`darktablerc`, `darktablerc-common`, `darktablerc-<label>`, `shortcutsrc`, `luarc`) | `src/common/darktable.c` (L1611–1712), `data/darktableconfig.xml.in` | 本家 darktable との設定互換を維持し、ユーザーの調整済み設定をそのまま利用できるようにするため。 |
| **XMP サイドカーの名前空間・タグ** (`darktable:*`, `Xmp.darktable.*`) | `src/common/exif.cc` (L3491–4747 ほか) | RAW に付随する `.xmp` 現像履歴は写真家の最重要資産。名前空間を変えると本家 darktable や他ツールとの相互運用が完全に破壊されるため。 |
| **`CMAKE_PROJECT_NAME` / `PACKAGE_NAME` の内部利用** | `CMakeLists.txt` (L20, L23), `src/config.cmake.h` (L9), `src/common/pwstorage/backend_libsecret.c` (L117, L146), `src/common/variables.c` (L959) | `PACKAGE_NAME` は GNOME Keyring / libsecret の `"magic"` 識別子（認証情報の検索キー）やデータ/プラグインのインストールパス、エクスポート変数に使われており、これを書き換えると保存済みパスワード参照やプラグイン探索が壊れるため。 |
| **プロセス識別子 / MIME / DBus・WMClass** (`org.darktable.darktable`, `application/x-darktable`, `StartupWMClass=darktable`) | `src/common/darktable.c` (L1574: `g_set_prgname`), `data/org.darktable.darktable.desktop.in` (L20, L23) | Wayland/X11 のウィンドウとアイコン紐付け、ファイル関連付け（`.dtstyle` 等）が外れるため。 |
| **ライセンス・著作権表示・著作者一覧** | `LICENSE`, `AUTHORS`, 各ソースファイルのヘッダー、`src/gui/about.c` (L34–36, L53), `src/gui/splash.c` (L130) | GPL-3.0-or-later の法的義務および上流開発者への敬意のため変更禁止。 |

---

## 3. 改称を実施する場合の作業手順案

改称は以下の段階に分けて実施し、各段階でビルド・起動・互換性チェックを行う。

### Step 1: 表示名専用定数の導入（内部識別子との分離）
1. `CMakeLists.txt` に `set(APP_DISPLAY_NAME "TALBOT")` を定義（`project(darktable ...)` は変更しない）。
2. `src/config.cmake.h` に `#define APP_DISPLAY_NAME "@APP_DISPLAY_NAME@"` を追加（`PACKAGE_NAME` は `"darktable"` のまま維持）。

### Step 2: GUI 最小限の表示名差し替え
1. ウィンドウタイトル: `src/gui/gtk.c` (L194, L1961), `src/views/darkroom.c` (L4989), `src/views/view.c` (L1612), `src/gui/welcome.c` (L669), `src/gui/gtk.c` (L1035) を `APP_DISPLAY_NAME` ベースに変更。
2. About ダイアログ: `src/gui/about.c` (L32) の `PACKAGE_NAME` を `APP_DISPLAY_NAME` に変更。フォーク先 URL・コメントを適切に更新（上流著作権・`darktable_authors.h` は維持）。
3. トップバーおよびスプラッシュのフォールバック文字: `src/libs/tools/darktable.c` (L251) と `src/gui/splash.c` (L88) を `APP_DISPLAY_NAME` に変更。

### Step 3: ワードマーク SVG の差し替え（デザイン決定後）
1. `data/pixmaps/dt_text.svg`（左上ロゴテキスト）と `data/pixmaps/darktable.svg`（スプラッシュ画面テキスト）を "TALBOT" ワードマークへ差し替え。
   - 暫定措置として、SVG を置かずにフォールバックの Pango テキスト描画（`APP_DISPLAY_NAME`）を使うことも可能。

### Step 4: OS メタデータ・インストーラ表示名の更新
1. Windows: `src/win/darktable.rc.in` の `ProductName` / `FileDescription`、`packaging/windows/darktable.iss.in` の表示名・ショートカット名、`cmake/darktable-packaging.cmake` の `CPACK_NSIS_DISPLAY_NAME` を更新。
   - **重要判断ポイント**: 本家 darktable と Windows に同時インストール可能にする場合、`darktable.iss.in` の `AppId`・`DefaultDirName`・コンテキストメニューレジストリキーを `TALBOT` 側へ分けるか、上書き互換にするかを事前に決める。
2. Linux: `data/org.darktable.darktable.desktop.in` の `Name` / `X-GNOME-FullName`、`data/org.darktable.darktable.appdata.xml.in` の `<name>` / `<description>` を更新。
3. macOS: `packaging/macosx/Info.plist` の `CFBundleDisplayName` / `CFBundleName` を更新。

### Step 5: ドキュメント・翻訳の整理と検証
1. `README.md` に TALBOT の説明と darktable フォークである旨を明記。
2. 変更した gettext 文字列（約 5〜10 箇所）について、少なくとも英語・日本語（`po/ja.po`）の翻訳を確認・補完。
3. 既存 darktable の `configdir`（`library.db`, `data.db`, `darktablerc`）および `.xmp` 付き RAW を読み込んで、設定・現像履歴・エクスポートが完全に維持されることを回帰確認。

---

## 4. 想定されるリスクと対策

| リスク | 影響 | 対策 |
| :--- | :--- | :--- |
| **`PACKAGE_NAME` / `CMAKE_PROJECT_NAME` を誤って変更する** | libsecret の保存パスワード参照失敗、プラグイン/データパス不整合、`$(DARKTABLE_NAME)` 等の挙動変化 | `CMAKE_PROJECT_NAME` は `"darktable"` のまま凍結し、表示専用の `APP_DISPLAY_NAME` のみを使う。 |
| **gettext `msgid` 変更による多言語未翻訳化** | `"Welcome to darktable!"` 等を直接書き換えると、20 言語以上の既存 `.po` がヒットせず英語に戻る | `msgid` 変更をウィンドウタイトル等の最小箇所に限定し、`"%s - darkroom preview"` のようにフォーマット分離するか、主要言語の `.po` を同時更新する。 |
| **CLI `--version` 出力変更による外部ツール互換破壊** | GIMP や外部スクリプトが `darktable-cli --version` の先頭文字列 `"darktable 5.6.2"` をパースしてバージョン判定している場合、起動失敗する恐れ | CLI の `--version` 出力形式は原則維持する（必要なら `TALBOT (darktable 5.6.2)` のように後方互換を検証してから判断）。 |
| **Windows インストーラでの本家との競合** | `darktable.iss.in` の `AppId` や `App Paths\darktable.exe` が本家と同一だと、インストール時に本家 darktable のアンインストールを促したりレジストリを上書きする | インストーラ配布前に「本家と共存するか／置き換えるか」の方針を確定する。 |
| **SVG ワードマーク未更新のまま残る** | ウィンドウタイトルだけ TALBOT になり、左上ロゴ（`dt_text.svg`）やスプラッシュ（`darktable.svg`）が `darktable` のまま残る | Step 2 と Step 3 をセットで実施し、GUI 目視確認を行う。 |
| **上流（darktable-org）からのマージ時コンフリクト** | 大量の翻訳ファイルやドキュメントを一括置換すると、今後の上流追従（5.6.x / 5.8 取り込み）で毎回コンフリクトする | 変更箇所を `APP_DISPLAY_NAME` 定義と最小限の UI・パッケージファイル（10〜15 ファイル程度）に局所化する。 |
