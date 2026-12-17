"""資料（private/deck/ 配下）の読み書き。パスは必ず private/deck/ の中に閉じる。"""
from __future__ import annotations
import os, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # slide-agent/
PRIVATE = Path(os.environ.get("SLIDE_AGENT_PRIVATE", ROOT / "private")).resolve()   # ユーザーのもの全部（Git 管理外）
DECKS = PRIVATE / "deck"                                 # 資料の本体（ホームに出るのはここ）
THEME = ROOT / "theme"
DECK_FILE = "deck.html"
BAK_FILE = ".deck.bak.html"
WELCOME = "ようこそ"                                    # 見本の資料のフォルダ（install.sh が入れる）。一覧ではいつもいちばん下


class DeckError(Exception):
    pass


def safe(rel: str) -> Path:
    """private/deck/ からの相対パス → 絶対パス。外に出るものは拒否。"""
    rel = (rel or "").strip().strip("/")
    p = (DECKS / rel).resolve()
    if p != DECKS and DECKS not in p.parents:
        raise DeckError(f"private/deck/ の外は開けない: {rel}")
    return p


def resolve_deck(arg: str) -> Path:
    """CLI 用：資料フォルダ・deck.html の絶対パス、または private/deck/ からの相対パス → 資料フォルダ。"""
    p = Path(arg).expanduser()
    if not p.is_absolute():
        p = (Path.cwd() / p) if (Path.cwd() / p).exists() else DECKS / arg
    p = p.resolve()
    if p.is_file():
        p = p.parent
    if not (p / DECK_FILE).exists():
        raise DeckError(f"資料が見つからない（{DECK_FILE} が無い）: {arg}")
    return p


def rel_of(deck_dir: Path) -> str:
    try:
        return str(deck_dir.resolve().relative_to(DECKS))
    except ValueError:
        return deck_dir.name


def tree() -> list[dict]:
    """ホーム用の階層。deck.html を持つフォルダ＝資料、それ以外＝フォルダ。"""
    def walk(d: Path) -> list[dict]:
        items = []
        for c in sorted(d.iterdir(), key=lambda x: x.name):
            if not c.is_dir() or c.name.startswith(".") or c.name == "assets":
                continue
            rel = str(c.relative_to(DECKS))
            welcome = rel.split("/")[0] == WELCOME
            if (c / DECK_FILE).exists():
                items.append({"type": "deck", "name": c.name, "path": rel, "welcome": welcome,
                              "mtime": (c / DECK_FILE).stat().st_mtime})
            else:
                items.append({"type": "folder", "name": c.name, "path": rel, "welcome": welcome, "children": walk(c)})
        # ようこそはいちばん下。それ以外はフォルダが先、資料が後
        return sorted(items, key=lambda x: (x["welcome"], x["type"] != "folder", x["name"]))
    DECKS.mkdir(parents=True, exist_ok=True)
    return walk(DECKS)


def stat(rel: str) -> str:
    f = safe(rel) / DECK_FILE
    if not f.exists():
        raise DeckError("資料が無い")
    return str(f.stat().st_mtime_ns)


def read(rel: str) -> tuple[str, str]:
    f = safe(rel) / DECK_FILE
    if not f.exists():
        raise DeckError("資料が無い")
    return f.read_text(encoding="utf-8"), str(f.stat().st_mtime_ns)


def write(rel: str, html: str, base: str | None, force: bool = False) -> str:
    """保存。base（読んだときの版）と今のファイルが違えば衝突として拒否。直前の版を .deck.bak.html に残す。"""
    d = safe(rel)
    f = d / DECK_FILE
    if not f.exists():
        raise DeckError("資料が無い")
    cur = str(f.stat().st_mtime_ns)
    if base and cur != base and not force:
        raise FileExistsError(cur)
    shutil.copy2(f, d / BAK_FILE)
    tmp = d / ".deck.tmp.html"
    tmp.write_text(html, encoding="utf-8")
    os.replace(tmp, f)
    return str(f.stat().st_mtime_ns)


NAME_RE = re.compile(r'^[^/\\:*?"<>|.][^/\\:*?"<>|]*$')


def new(rel: str) -> str:
    """新しい資料を作る。rel = "フォルダ/資料名"。"""
    parts = [x for x in (rel or "").strip().strip("/").split("/") if x]
    if not parts or not all(NAME_RE.match(x) for x in parts):
        raise DeckError("名前に使えない文字がある")
    d = safe("/".join(parts))
    if d.exists():
        raise DeckError("同じ名前のものがもうある")
    d.mkdir(parents=True)   # assets/ は最初の画像を足したときに save_asset が作る（空のフォルダを置かない）
    tpl = (THEME / "new.html").read_text(encoding="utf-8")
    html = (tpl.replace("{{THEME}}", (THEME / "default.css").read_text(encoding="utf-8").strip())
               .replace("{{VARS}}", (THEME / "vars.css").read_text(encoding="utf-8").strip())
               .replace("{{TITLE}}", parts[-1]))
    (d / DECK_FILE).write_text(html, encoding="utf-8")
    return "/".join(parts)


IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
VIDEO_EXT = {".mp4", ".webm", ".mov"}
MAX_ASSET = 30 * 1024 * 1024
MAX_VIDEO = 300 * 1024 * 1024
BAD_NAME = re.compile(r"[^\w\-.]+")


def save_asset(rel: str, name: str, data: bytes) -> str:
    """画像・動画を {資料}/assets/ に保存。同じ名前があれば -2, -3 … を付ける。返り値は deck.html に書く src。"""
    d = safe(rel)
    if not (d / DECK_FILE).exists():
        raise DeckError("資料が無い")
    stem, ext = os.path.splitext(Path(name or "image.png").name)
    ext = ext.lower()
    if ext not in IMAGE_EXT | VIDEO_EXT:
        raise DeckError("画像は PNG・JPEG・GIF・WebP・SVG、動画は MP4・WebM・MOV だけ")
    video = ext in VIDEO_EXT
    if not data or len(data) > (MAX_VIDEO if video else MAX_ASSET):
        raise DeckError(f"{'動画' if video else '画像'}が空か、大きすぎる（{'300' if video else '30'}MB まで）")
    stem = BAD_NAME.sub("_", stem).strip("._") or "image"
    assets = d / "assets"
    assets.mkdir(exist_ok=True)
    out, i = assets / f"{stem}{ext}", 2
    while out.exists():
        out, i = assets / f"{stem}-{i}{ext}", i + 1
    out.write_bytes(data)
    return f"assets/{out.name}"


def export_path(deck_dir: Path, ext: str, dest: str | None = None) -> Path:
    """コマンドで書き出すときの保存先。
    dest を省くと ~/Downloads、フォルダならその中に「資料名.ext」。同じ名前があれば -2, -3 … を付ける。
    dest がファイル名なら、そのまま（上書きする）。"""
    name = f"{deck_dir.name}.{ext}"
    if dest:
        p = Path(dest).expanduser().resolve()
        if not (p.is_dir() or dest.endswith("/")):
            p.parent.mkdir(parents=True, exist_ok=True)
            return p
        folder = p
    else:
        folder = Path.home() / "Downloads"
    folder.mkdir(parents=True, exist_ok=True)
    out, i = folder / name, 2
    while out.exists():
        out, i = folder / f"{deck_dir.name}-{i}.{ext}", i + 1
    return out
