import json
import re
from uuid import UUID

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .models import NotesLibrary


MAX_LIBRARY_BYTES = 16 * 1024 * 1024
NOTE_ID = re.compile(r"[a-zA-Z0-9_-]{1,80}")
IMAGE_PREFIXES = ("data:image/jpeg;base64,", "data:image/png;base64,")


def empty_library():
    return {"version": 1, "categories": [], "books": []}


def valid_id(value):
    return isinstance(value, str) and bool(NOTE_ID.fullmatch(value))


def entries(values):
    if not isinstance(values, list):
        raise ValueError
    by_id = {}
    for entry in values:
        if not isinstance(entry, dict) or not valid_id(entry.get("id")) or entry["id"] in by_id:
            raise ValueError
        by_id[entry["id"]] = entry
    return by_id


def validate_library(library):
    if not isinstance(library, dict) or type(library.get("version")) is not int or library["version"] != 1:
        raise ValueError
    categories = entries(library.get("categories"))
    for category in categories.values():
        if not isinstance(category.get("title"), str) or not category["title"].strip():
            raise ValueError
    for book in entries(library.get("books")).values():
        if not isinstance(book.get("title"), str) or not book["title"].strip():
            raise ValueError
        category = book.get("categoryId")
        if category is not None and (not valid_id(category) or category not in categories):
            raise ValueError
        if any(not isinstance(book.get(field, ""), str) for field in (
            "note", "cover", "coverColor", "coverFont", "titleColor", "coverImage",
        )):
            raise ValueError
        if book.get("coverImage") and not book["coverImage"].startswith(IMAGE_PREFIXES):
            raise ValueError
        pages = entries(book.get("pages"))
        last_page = book.get("lastPageId")
        if not pages or (last_page is not None and (not valid_id(last_page) or last_page not in pages)):
            raise ValueError
        for page in pages.values():
            if not isinstance(page.get("title", ""), str) or not isinstance(page.get("markdown", ""), str):
                raise ValueError
            for block in entries(page.get("blocks", [])).values():
                if not isinstance(block.get("text"), str) or not isinstance(block.get("source", ""), str):
                    raise ValueError
            images = page.get("images", {})
            if not isinstance(images, dict) or any(
                not valid_id(key) or not isinstance(value, str) or not value.startswith(IMAGE_PREFIXES)
                for key, value in images.items()
            ):
                raise ValueError


def merge_backup(current, backup):
    categories = {item["id"]: item for item in current["categories"]}
    category_ids = {item["title"]: item["id"] for item in current["categories"]}
    imported_category_ids = {}
    for item in backup["categories"]:
        category_id = item["id"]
        if category_id not in categories:
            category_id = category_ids.get(item["title"], category_id)
            categories.setdefault(category_id, item)
            category_ids[item["title"]] = category_id
        imported_category_ids[item["id"]] = category_id

    books = {book["id"]: book for book in current["books"]}
    before = len(books)
    for book in backup["books"]:
        books.setdefault(book["id"], {**book, "categoryId": imported_category_ids.get(book.get("categoryId"))})
    return {"version": 1, "categories": list(categories.values()), "books": list(books.values())}, len(books) - before


@login_required
@require_GET
@never_cache
def notes_home(request):
    notes = NotesLibrary.objects.filter(user=request.user).first()
    return render(request, "notes/index.html", {"notes_state": {
        "library": notes.content if notes else empty_library(),
        "revision": notes.revision if notes else "",
        "account": str(request.user.pk),
    }})


def reject_constant(_value):
    raise ValueError


@login_required
@require_POST
@never_cache
def notes_save(request):
    raw = request.read(MAX_LIBRARY_BYTES + 1)
    if len(raw) > MAX_LIBRARY_BYTES:
        return JsonResponse({"error": "笔记库太大，请先导出备份。"}, status=413)
    try:
        payload = json.loads(raw, parse_constant=reject_constant)
        if not isinstance(payload, dict):
            raise ValueError
        if payload.get("account") != str(request.user.pk):
            return JsonResponse({"error": "当前登录账户已变更，请先导出本页内容，再刷新。"}, status=403)
        base = payload["revision"]
        revision = payload["nextRevision"]
        if not isinstance(base, str) or not isinstance(revision, str) or revision != str(UUID(revision)) or revision == base:
            raise ValueError
        importing = "backup" in payload
        library = payload["backup" if importing else "library"]
        validate_library(library)
    except (KeyError, ValueError, RecursionError):
        return JsonResponse({"error": "笔记数据格式不正确。"}, status=400)

    notes, _ = NotesLibrary.objects.get_or_create(user=request.user, defaults={"content": empty_library()})
    if notes.revision != base:
        return JsonResponse({"error": "另一个页面已更新笔记。请先导出本页内容，再刷新。"}, status=409)
    response = {"revision": revision}
    if importing:
        library, count = merge_backup(notes.content, library)
        if len(json.dumps(library, ensure_ascii=False).encode("utf-8", errors="surrogatepass")) > MAX_LIBRARY_BYTES:
            return JsonResponse({"error": "合并后的笔记库太大，未导入。"}, status=413)
        response.update({"library": library, "imported": count})
    updated = NotesLibrary.objects.filter(user=request.user, revision=base).update(content=library, revision=revision)
    if not updated:
        return JsonResponse({"error": "另一个页面已更新笔记。请先导出本页内容，再刷新。"}, status=409)
    return JsonResponse(response)
