import copy
import csv
import gzip
import io
import json
import hashlib
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import model
import release
import assets
import table_index
import workspace
from unittest.mock import patch

class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [json.loads(x) for x in (HERE / "sample.jsonl").read_bytes().splitlines()]

    def test_actual_certified_witnesses(self):
        report = release.verify_sample()
        self.assertEqual(report["witnesses"], len(self.rows))
        self.assertFalse(report["complete_classification_replayed"])

    def test_bad_distance_coefficient_and_order_rejected(self):
        for mode in ("coefficient", "order", "check", "width", "dimension"):
            row = copy.deepcopy(self.rows[0])
            if mode == "coefficient": row["error_coefficient"] += 1
            if mode == "order": row["schedule"]["order_1based"][0] = row["schedule"]["order_1based"][1]
            if mode == "check": row["check_rows"][0] ^= 1
            if mode == "width": row["w"] += 1
            if mode == "dimension": row["intrinsic_k"] -= 1
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                model.verify_explicit(row)

    def test_duplicate_matrix_column_rejected(self):
        row = copy.deepcopy(self.rows[0])
        for field in ("logical_rows", "check_rows"):
            row[field] = [(x & ~2) | ((x & 1) << 1) for x in row[field]]
        with self.assertRaisesRegex(ValueError, "Repeated full column"):
            model.verify_explicit(row)

    def test_path_escape_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("../outside", "/outside", "C:/outside", "dir\\outside"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    release.safe_path(Path(tmp), name)
            root = Path(tmp) / "root"; root.mkdir()
            (root / "outside").symlink_to(Path(tmp))
            with self.assertRaises(ValueError):
                release.safe_path(root, "outside/file")

    def test_real_csv_roundtrip_and_invalid_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "table.csv.gz"
            with gzip.open(path, "wt", newline="") as f:
                writer = csv.writer(f); writer.writerow(model.FIELDS)
                writer.writerows([[row[k] for k in model.FIELDS] for row in self.rows])
            self.assertEqual(list(release.table_rows(path)), [{k:r[k] for k in model.FIELDS} for r in self.rows])
            for replacement in ("31", "-1", "nan", "30.0"):
                row = {k:self.rows[0][k] for k in model.FIELDS}; row["n"] = replacement
                with gzip.open(path, "wt", newline="") as f:
                    writer = csv.writer(f); writer.writerow(model.FIELDS); writer.writerow([row[k] for k in model.FIELDS])
                with self.subTest(value=replacement), self.assertRaises(ValueError):
                    list(release.table_rows(path))

    def test_external_manifest_requires_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"; path.write_text("{}")
            with self.assertRaisesRegex(ValueError, "requires --manifest-sha256"):
                release.load_manifest(path)

    def test_public_manifest_and_coherent_table_replacement(self):
        value = release.load_manifest(HERE / "data-release.json")
        self.assertEqual(value["classification"]["pareto_triples"], 59345665)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"
            release.asset(value, "frontier_table")["sha256"] = "1" * 64
            path.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError, "original certified"):
                release.load_manifest(path, release.digest(path))

    def test_download_accepts_only_current_and_original_release_locations(self):
        manifest = release.load_manifest(HERE / "data-release.json")
        new = "https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/download/distance-2-v1/"
        old = "https://github.com/AWillsQuantum/generalised_triorthogonal_classification/releases/download/distance-2-v1/"
        self.assertEqual(manifest["download_prefix"], new)
        item = release.asset(manifest, "frontier_table")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"
            for prefix in (new, old, new + "../"):
                with self.subTest(prefix=prefix):
                    manifest["download_prefix"] = prefix
                    path.write_text(json.dumps(manifest))
                    argv = ["release.py", "download", "--data", tmp, "--manifest",
                            str(path), "--manifest-sha256", release.digest(path)]
                    with patch.object(sys, "argv", argv), patch.object(
                            release.urllib.request, "urlopen", side_effect=RuntimeError("network boundary")) as request:
                        if prefix in (new, old):
                            with self.assertRaisesRegex(RuntimeError, "network boundary"):
                                release.main()
                            self.assertEqual(request.call_args.args[0].full_url, prefix + item["path"])
                        else:
                            with self.assertRaisesRegex(ValueError, "Unexpected release download location"):
                                release.main()
                            request.assert_not_called()

    def test_local_sqlite_index_exact_costs(self):
        with tempfile.TemporaryDirectory() as tmp:
            table = Path(tmp) / "table.csv.gz"
            with gzip.open(table, "wt", newline="") as f:
                writer = csv.writer(f); writer.writerow(model.FIELDS)
                writer.writerows([[row[k] for k in model.FIELDS] for row in self.rows])
            db = Path(tmp) / "index.sqlite"
            report = table_index.build(table, db, release.digest(table), len(self.rows),
                                       len({r['output_id'] for r in self.rows}))
            self.assertEqual(report["rows"], len(self.rows))
            for label in {r['output_id'] for r in self.rows}:
                self.assertEqual(table_index.query(db, label), sorted(
                    [{k:r[k] for k in model.FIELDS} for r in self.rows if r['output_id'] == label],
                    key=lambda r:(r['n'],r['N'],r['w'])))
            with self.assertRaisesRegex(ValueError, "already exists"):
                table_index.build(table, db, release.digest(table), len(self.rows), len(self.rows))
            bad = Path(tmp) / "bad.sqlite"
            with self.assertRaisesRegex(ValueError, "row count"):
                table_index.build(table, bad, release.digest(table), len(self.rows)+1, 0)
            self.assertFalse(bad.exists())

    def archive_fixture(self, root, mode="good"):
        data = b"Exact finite scientific payload.\n"
        name = "distance_two_classification/data/test.txt"
        if mode == "traversal": name = "../outside"
        members = [dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                        original_bytes=len(data), original_sha256=hashlib.sha256(data).hexdigest(),
                        projection="byte-exact", original_path="data/test.txt", path_projections=[])]
        inv = dict(schema="d2-public-asset-member-inventory-v1", name="fixture", members=members)
        inventory = root / "members.json.gz"
        with gzip.open(inventory, "wt") as f: json.dump(inv, f)
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode="w") as tar:
            info = tarfile.TarInfo(name); info.size = len(data)
            if mode == "symlink": info.type = tarfile.SYMTYPE; info.linkname = "/outside"
            tar.addfile(info, io.BytesIO(data))
            if mode == "duplicate": tar.addfile(info, io.BytesIO(data))
            embedded = dict(schema="d2-public-asset-members-v1", name="fixture", members=members)
            if mode == "embedded": embedded['members'] = []
            body = json.dumps(embedded).encode()
            info = tarfile.TarInfo("D2-ASSET-MEMBERS.json"); info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
        content = raw.getvalue()
        if mode == "truncated": content = content[:600]
        paths = []
        for i, part in enumerate((content[:733], content[733:])):
            path = root / ("part" + str(i)); path.write_bytes(part)
            paths.append(dict(path=path.name, bytes=len(part), sha256=release.digest(path)))
        return dict(name="fixture", inventory=dict(path=inventory.name, bytes=inventory.stat().st_size,
                        sha256=release.digest(inventory)), parts=paths,
                    encoding="concatenate-parts-then-tar", member_count=1, unpacked_bytes=len(data),
                    embedded_inventory="D2-ASSET-MEMBERS.json")

    def test_archive_resume_and_changed_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); spec = self.archive_fixture(root); dest = root / "workspace"
            self.assertEqual(assets.unpack_package(root, dest, spec)["installed"], 1)
            self.assertEqual(assets.unpack_package(root, dest, spec)["reused"], 1)
            (dest / "distance_two_classification/data/test.txt").write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "Changed existing"):
                assets.unpack_package(root, dest, spec)

    def test_archive_bad_members_fail_closed(self):
        for mode in ("traversal", "symlink", "duplicate", "embedded", "truncated"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp); spec = self.archive_fixture(root, mode)
                with self.assertRaises((ValueError, tarfile.ReadError)):
                    assets.unpack_package(root, root / "workspace", spec)

    def test_source_assembly_rejects_changed_shared_foundation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "checkout"; root.mkdir()
            package = root / "distance_two"; package.mkdir()
            (package / "source-manifest.json").write_text(json.dumps(dict(
                schema="d2-public-mathematical-source-bundle-v1", files=[])))
            pins = []
            for name in ("requirements.txt", "THIRD_PARTY_NOTICES.md", "LICENSE_DATA.md"):
                p = root / name; p.write_bytes(b"original")
                pins.append(dict(path=name, bytes=8, sha256=release.digest(p)))
            (root / "MANIFEST.json").write_text(json.dumps(dict(
                schema="triorthogonal-release-file-manifest-v1", files=pins)))
            (root / "requirements.txt").write_bytes(b"modified")
            dest = Path(tmp) / "assembled"
            with patch.object(workspace, "ROOT", root), patch.object(workspace, "HERE", package):
                with self.assertRaisesRegex(ValueError, "Changed foundation"):
                    workspace.assemble(dest)
            self.assertFalse(dest.exists())

if __name__ == "__main__":
    unittest.main()
