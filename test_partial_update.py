"""Simulate a v1.1.6 install whose old updater replaced only
bible_search_lite.py, and check the new file finishes the update."""
import os, re, sys, io, types, urllib.request, pathlib, shutil

SRC = pathlib.Path(__file__).with_name("bible_search_lite.py").read_text(encoding="utf-8")
start = SRC.index("def _finish_partial_update")
end = SRC.index('if __name__ == "__main__":\n    _finish_partial_update()')
CODE = SRC[start:end]
VERSION = re.search(r'^VERSION = "([^"]+)"', SRC, re.M).group(1)

def make_install(tmp, version_txt):
    folder = tmp / "install"
    folder.mkdir()
    (folder / "VERSION.txt").write_text(version_txt + "\n")
    (folder / "bible_search_lite.py").write_text("# new main file\n")
    (folder / "translation_compare.py").write_text("OLD = True\n")
    return folder

def run(folder, served, monkey_calls):
    ns = {"os": os, "sys": sys, "urllib": urllib, "VERSION": VERSION,
          "__file__": str(folder / "bible_search_lite.py")}
    exec(CODE, ns)
    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass
    def fake_urlopen(request, timeout=0):
        url = request.full_url
        monkey_calls.append(url)
        name = url.split(f"/v{VERSION}/", 1)[1]
        if name not in served:
            raise urllib.error.URLError("404 " + name)
        return Resp(served[name])
    real = urllib.request.urlopen
    urllib.request.urlopen = fake_urlopen
    execs = []
    real_execv = os.execv
    os.execv = lambda exe, args: execs.append(args)
    os.environ.pop("BSL_REPAIR_DONE", None)
    try:
        ns["_finish_partial_update"]()
    finally:
        urllib.request.urlopen = real
        os.execv = real_execv
        os.environ.pop("BSL_REPAIR_DONE", None)
    return execs

SERVED = {
    "update_files.txt": b"# list\nbible_search_lite.py\ntranslation_compare.py\nbible_search_ui/ui/widgets.py\nbible_search_lite.png\nVERSION.txt\n",
    "translation_compare.py": b"NEW = True\n",
    "bible_search_ui/ui/widgets.py": b"class VerseItemWidget: pass\n",
    "bible_search_lite.png": b"\x89PNG\r\n\x1a\nbinary",
    "VERSION.txt": f"v{VERSION}\n".encode(),
}

def test_partial_update_is_finished(tmp_path):
    folder = make_install(tmp_path, "v1.1.6")
    calls = []
    execs = run(folder, SERVED, calls)
    assert (folder / "translation_compare.py").read_text() == "NEW = True\n"
    assert (folder / "bible_search_ui/ui/widgets.py").exists()
    assert (folder / "bible_search_lite.png").read_bytes() == SERVED["bible_search_lite.png"]
    assert (folder / "VERSION.txt").read_text().strip() == f"v{VERSION}"
    assert (folder / "bible_search_lite.py").read_text() == "# new main file\n"   # not re-fetched
    backups = list((folder / "update_backup").glob("partial_update_*"))
    assert backups and (backups[0] / "translation_compare.py").read_text() == "OLD = True\n"
    assert execs, "the program should restart"
    assert not any(u.endswith("/bible_search_lite.py") for u in calls)

def test_matching_version_does_nothing(tmp_path):
    folder = make_install(tmp_path, f"v{VERSION}")
    calls = []
    assert run(folder, SERVED, calls) == [] and calls == []

def test_missing_version_file_does_nothing(tmp_path):
    folder = make_install(tmp_path, "v1.1.6")
    (folder / "VERSION.txt").unlink()
    calls = []
    assert run(folder, SERVED, calls) == [] and calls == []

def test_a_failed_download_changes_nothing(tmp_path):
    folder = make_install(tmp_path, "v1.1.6")
    served = dict(SERVED); del served["bible_search_ui/ui/widgets.py"]
    calls = []
    assert run(folder, served, calls) == []
    assert (folder / "translation_compare.py").read_text() == "OLD = True\n"
    assert (folder / "VERSION.txt").read_text().strip() == "v1.1.6"
    assert not (folder / "update_backup").exists()

def test_broken_python_is_refused(tmp_path):
    folder = make_install(tmp_path, "v1.1.6")
    served = dict(SERVED); served["translation_compare.py"] = b"def broken(:\n"
    calls = []
    assert run(folder, served, calls) == []
    assert (folder / "translation_compare.py").read_text() == "OLD = True\n"

def test_odd_file_names_are_refused(tmp_path):
    folder = make_install(tmp_path, "v1.1.6")
    served = dict(SERVED); served["update_files.txt"] = b"../../evil.py\n"
    calls = []
    assert run(folder, served, calls) == []
    assert not (tmp_path / "evil.py").exists()
