"""Independent P06 fixtures. No connection to Maya, owner assets or an external service."""
import copy
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

P06 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P06.parent))
from p06.colors import BaseColor, read_colors
from p06.projection import Camera, mask_for, pick, render


def patch_part(key, screen_coords, depth):
    if not isinstance(depth, (tuple, list)):
        depth = [depth]*len(screen_coords)
    # For a [0, 8] square with +X toward the observer, u=-Z and v=Y.
    positions = [(d, 8-y, -x) for (x, y), d in zip(screen_coords, depth)]
    return {"id": key, "positions": positions, "triangles": [(0, 1, 2)],
            "uvs": None, "normals": None, "material": None}


def weights(tri, x, y):
    (ax, ay), (bx, by), (cx, cy) = tri
    det = (by-cy)*(ax-cx) + (cx-bx)*(ay-cy)
    a = ((by-cy)*(x-cx) + (cx-bx)*(y-cy))/det
    b = ((cy-ay)*(x-cx) + (ax-cx)*(y-cy))/det
    return a, b, 1-a-b


def owned_raster(parts):
    return render(parts, {None: BaseColor(double_sided=True)}, Camera("+X", (0, 0, 8, 8), 8, 8))


class IndependentProjection(unittest.TestCase):
    def setUp(self):
        self.coords = [(0.83, 0.91), (7.12, 1.21), (1.34, 7.13)]
        self.full = [(0, 0), (8, 0), (8, 8), (0, 8)]

    def test_per_pixel_depth_and_disjoint_part_local_face_zero(self):
        a = patch_part("n0:m0:p0", self.coords, [0, 6, 0])
        b = patch_part("n1:m1:p0", self.coords, 2.123)
        raster = owned_raster([a, b])
        found = {a["id"]:set(), b["id"]:set()}
        for y in range(8):
            for x in range(8):
                w = weights(self.coords, x+0.5, y+0.5)
                index = int(raster.ids[y, x])
                if min(w) < 0:
                    self.assertEqual(index, -1)
                    continue
                expected = a["id"] if w[1]*6 > 2.123 else b["id"]
                self.assertGreaterEqual(index, 0)
                self.assertEqual(tuple(raster.refs[index]), (expected, 0))
                found[expected].add((x, y))
        self.assertTrue(all(len(points) >= 3 for points in found.values()))
        count = sum(map(len, found.values()))
        for i, (pid, face) in enumerate(raster.refs):
            self.assertEqual(int(raster.footprint[i]), count)
            coverage = len(found[pid])/count
            if coverage > .51:
                self.assertIn((pid, face), pick(raster,self.full,min_fraction=coverage-.000001,min_pixels=3))
                self.assertNotIn((pid, face),pick(raster,self.full,min_fraction=coverage+.000001,min_pixels=3))
            else:
                self.assertNotIn((pid,face),pick(raster,self.full,min_fraction=.51,min_pixels=3))
            data = mask_for(raster, {(pid, face)}, (177, 23, 56))
            with Image.open(BytesIO(data)) as image:
                self.assertEqual(image.mode, "RGBA")
                colored = {(x,y) for y in range(8) for x in range(8) if image.getpixel((x,y))[3]}
                self.assertEqual(colored,found[pid])

    def test_hidden_and_identical_depth_faces_never_enter_proposals(self):
        back = patch_part("n0:m0:p0", self.coords, 2)
        fore = patch_part("n1:m1:p0", self.coords, 4)
        for order in ([back,fore],[fore,back]):
            r=owned_raster(order)
            self.assertEqual(pick(r, self.full), {(fore["id"], 0)})
        tied = owned_raster([back, patch_part("n2:m2:p0",self.coords,2)])
        interior = [(x,y) for x in range(8) for y in range(8)
                    if min(weights(self.coords,x+.5,y+.5)) > 0]
        self.assertTrue(all(int(tied.ids[y,x]) == -2 for x,y in interior))
        self.assertFalse(pick(tied,self.full))

    def test_clipped_and_tiny_visibility_cannot_be_entire_faces(self):
        clipped = patch_part("n0:m0:p0", [(-3.11,1.22),(7.15,.83),(.96,7.72)], 2)
        r=owned_raster([clipped])
        self.assertFalse(bool(r.framed[0]))
        self.assertFalse(pick(r,self.full))
        only = patch_part("n0:m0:p0", self.coords, 2)
        r=owned_raster([only])
        inside = [(x,y) for x in range(8) for y in range(8)
                  if min(weights(self.coords,x+.5,y+.5)) > 0]
        x,y = inside[0]
        tiny=[(x+.3,y+.3),(x+.7,y+.3),(x+.7,y+.7),(x+.3,y+.7)]
        self.assertFalse(pick(r,tiny,min_fraction=.51,min_pixels=3))

    def test_three_almost_coincident_layers_do_not_depend_on_source_order(self):
        layers = [patch_part(f"n{i}:m0:p0", self.coords, z)
                  for i,z in enumerate((0,.75e-10,1.5e-10))]
        for order in permutations(layers):
            r = owned_raster(list(order))
            self.assertFalse(pick(r,self.full))
            self.assertEqual(int(r.ids[2,2]), -2)
        front = patch_part("n3:m0:p0",self.coords,5e-10)
        self.assertEqual(pick(owned_raster([*layers, front]),self.full), {(front["id"],0)})

    def test_ring_hole_vetoes_inner_and_straddling_faces(self):
        outer = [(.1,.1),(7.9,.1),(7.9,7.9),(.1,7.9)]
        hole = [(3.4,1.3),(7.5,1.3),(7.5,7.55),(3.4,7.55)]
        ring = patch_part("n0:m0:p0", [(.21,.93),(2.95,1.11),(.26,6.21)], 2)
        interior = patch_part("n1:m1:p0", [(3.81,1.81),(7.08,1.76),(3.69,6.21)],2)
        r = owned_raster([ring,interior])
        self.assertEqual(pick(r,outer),{(ring["id"],0),(interior["id"],0)})
        self.assertEqual(pick(r,outer,holes=[hole]),{(ring["id"],0)})
        r = owned_raster([patch_part("n0:m0:p0", self.coords, 2)])
        one_center_hole = [(2.31,2.31),(2.71,2.31),(2.71,2.71),(2.31,2.71)]
        self.assertGreater(r.footprint[0], 10)
        self.assertFalse(pick(r,outer,holes=[one_center_hole]))

    def test_active_vertex_color_is_not_omitted_from_anatomical_image(self):
        from p05.geometry_input import read_parts
        from p05.tests.test_independent import sample_document, pack_glb

        doc, binary=sample_document()
        attributes=doc["meshes"][0]["primitives"][0]["attributes"]
        attributes["COLOR_0"]=attributes["NORMAL"]
        glb=pack_glb(doc,binary)
        with self.assertRaisesRegex(ValueError,r"^HOLD_"):
            read_colors(glb,read_parts(glb))

    def test_seed_shape_and_polygon_abuse_cannot_silently_select_faces(self):
        r=owned_raster([patch_part("n0:m0:p0",self.coords,2)])
        for extra in ({"min_fraction":True},{"min_fraction":float("nan")},{"holes":{}},{"holes":""}):
            with self.subTest(fields=extra),self.assertRaisesRegex(ValueError,"HOLD_"):
                pick(r,self.full,**extra)
        for bad in ([(0,0),(8,8),(8,0),(0,8)],[(0,0),(8,0),(8,0),(0,8)],
                    [(0,0),(8,0),(float("inf"),3)],[(0,0),(True,4),(2,1)]):
            with self.subTest(polygon=bad),self.assertRaisesRegex(ValueError,"HOLD_"):
                pick(r,bad)


def decision(region, label, faces, *, choice="confirm", protected=False, asymmetric=False, loops=()):
    return {"region": region, "faces": faces, "label": label, "decision": choice, "protect": protected,
            "intentional_asymmetry": asymmetric, "loops": list(loops)}


class IndependentContours(unittest.TestCase):
    def test_two_contours_of_annulus_are_source_edges_with_unresolved_anatomy(self):
        from p05.geometry import analyze_geometry
        from p06.proposal import _proposal_content

        outer=[(0,0),(4,0),(4,4),(0,4)]
        inner=[(1,1),(3,1),(3,3),(1,3)]
        faces=[]
        for a in range(4):
            b=(a+1)%4
            faces.extend([(a,b,b+4),(a,b+4,a+4)])
        faces.extend([(4,5,6),(4,6,7)])
        p={"id":"n0:m0:p0","node_index":0,"mesh_index":0,"primitive_index":0,"material":None,
           "normals":None,"uvs":None,"positions":[(x,y,0) for x,y in outer+inner],"triangles":faces}
        structure,maps=analyze_geometry([p])
        rid,=maps["regions"]
        rows=[decision(rid,"MOUTH",list(range(8)),loops=["mouth_loop"]),
              decision(rid,"ACCESSORY",[8],protected=True,asymmetric=True),
              decision(rid,"EYE",[9],choice="reject")]
        semantic={"regions":rows, "symmetry":[], "defaults":["PRESERVE"]}
        raw=copy.deepcopy([p,structure,maps,semantic])
        result=_proposal_content([p],{"structure":structure,"snapshot":{}},maps,semantic,{},lambda:None)
        region,=result["regions"]
        area,accessory=region["confirmed_areas"]
        self.assertEqual(region["surface_area_m2"],16)
        self.assertEqual(area["surface_area_m2"],12)
        self.assertEqual(accessory["surface_area_m2"],2)
        self.assertEqual(area["guide_status"],"ARTIST_GUIDE_REQUIRED")
        self.assertEqual(area["boundary"]["classification"],"MULTIPLE_CLOSED_LOOPS")
        expected_outer={(0,1),(1,2),(2,3),(0,3)}
        expected_inner={(4,5),(5,6),(6,7),(4,7)}
        self.assertEqual(set(map(tuple,area["boundary"]["source_open_edges"])),expected_outer)
        self.assertEqual(set(map(tuple,area["boundary"]["mask_interface_edges"])),expected_inner)
        components=area["boundary"]["components"]
        self.assertEqual(len(components),2)
        visited=[]
        for component in components:
            chain,=component["chains"]
            self.assertEqual(chain[0],chain[-1])
            visited.extend(tuple(sorted(pair)) for pair in zip(chain,chain[1:]))
        self.assertEqual(len(visited),len(set(visited)))
        self.assertEqual(set(visited),expected_outer|expected_inner)
        self.assertEqual(region["protected_face_indices"],[8])
        self.assertEqual(region["intentional_asymmetry_face_indices"],[8])
        self.assertEqual(region["unconfirmed_face_indices"],[9])
        self.assertEqual(region["rejected_labels"][0]["face_indices"],[9])
        self.assertFalse(result["authorizes_execution"])
        self.assertEqual(result["geometry_mutations"],[])
        self.assertEqual(result["retopology"],"NOT_RUN")
        self.assertEqual(raw, [p,structure,maps,semantic])


class IndependentPropose(unittest.TestCase):
    def setUp(self):
        from p05.pipeline import analyze, review_plan
        from p05.tests.test_independent import SealedFixture

        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.f=SealedFixture(self.root)
        f=self.f
        args=(f.run,f.original,f.reports,f.pin,f.jobs)
        self.analysis=analyze(*args)
        content=(self.analysis/"analysis.json").read_bytes()
        self.analysis_sha=sha256(content).hexdigest()
        a=json.loads(content)
        self.rids=[r["id"] for r in a["structure"]["regions"]]
        self.decisions=self.root/"artist.json"
        doc={"schema":"semantic-decisions/v1","analysis_sha256":self.analysis_sha,
             "snapshot_sha256":a["snapshot_sha256"],"symmetry":[],
             "regions":[decision(self.rids[0],"EYE","all",loops=["eye_loop"]),
                        decision(self.rids[1],"MOUTH","all",choice="reject")]}
        self.decisions.write_text(json.dumps(doc,sort_keys=True),encoding="utf8")
        self.plan=review_plan(*args,self.analysis,self.analysis_sha,self.decisions)
        self.plan_sha=sha256((self.plan/"plan.json").read_bytes()).hexdigest()

    def call(self, *, analysis=None, analysis_sha=None, plan=None, plan_sha=None, check=None):
        from p06.proposal import propose

        f=self.f
        return propose(f.run,f.original,f.reports,f.pin,f.jobs,analysis or self.analysis,
                       analysis_sha or self.analysis_sha,self.decisions,plan or self.plan,
                       plan_sha or self.plan_sha,check=check)

    def immutable(self):
        files={p:sha256(p.read_bytes()).hexdigest() for folder in
               (self.f.run,self.f.original,self.f.reports,self.analysis,self.plan)
               for p in folder.rglob("*") if p.is_file()}
        files[self.decisions]=sha256(self.decisions.read_bytes()).hexdigest()
        return files

    def test_proposal_pins_view_and_affirmative_faces_only(self):
        before=self.immutable()
        out=self.call()
        self.assertEqual({p.name for p in out.iterdir()},{"proposal.json","manifest.json"})
        raw=(out/"proposal.json").read_bytes()
        p=json.loads(raw)
        receipt=json.loads((out/"manifest.json").read_bytes())
        self.assertEqual(receipt["files"],{"proposal.json":sha256(raw).hexdigest()})
        self.assertEqual(p["input_pins"]["analysis_sha256"],self.analysis_sha)
        self.assertEqual(p["input_pins"]["semantic_plan_sha256"],self.plan_sha)
        self.assertEqual(p["input_pins"]["decisions_sha256"],sha256(self.decisions.read_bytes()).hexdigest())
        self.assertIs(p["authorizes_execution"],False)
        self.assertEqual(p["exports"],[])
        self.assertEqual(p["geometry_mutations"],[])
        self.assertEqual(p["quality"],"NOT_VERIFIED")
        self.assertFalse(p["symmetry"]["confirmed_pairs"])
        regions={r["id"]:r for r in p["regions"]}
        positive,=regions[self.rids[0]]["confirmed_areas"]
        self.assertEqual(positive["face_indices"],[0])
        self.assertEqual(positive["guide_status"],"BOUNDARY_CANDIDATE")
        self.assertEqual(regions[self.rids[1]]["confirmed_areas"],[])
        self.assertEqual(regions[self.rids[1]]["unconfirmed_face_indices"],[1])
        self.assertNotIn(self.f.private.encode(),raw)
        self.assertNotIn(self.root.name.encode(),raw)
        self.assertEqual(before,self.immutable())

    def test_rehashed_forged_P05_plan_cannot_authorize(self):
        fake=json.loads((self.plan/"plan.json").read_bytes())
        fake["regions"][1]["decision"]="confirm"
        fake["authorizes_execution"]=True
        raw=json.dumps(fake,sort_keys=True,separators=(",",":")).encode()
        (self.plan/"plan.json").write_bytes(raw)
        forged=sha256(raw).hexdigest()
        manifest=self.plan/"manifest.json"
        m=json.loads(manifest.read_bytes());m["files"]["plan.json"]=forged
        manifest.write_text(json.dumps(m),encoding="utf8")
        before=set(self.f.jobs.iterdir())
        with self.assertRaisesRegex(ValueError,r"^HOLD_"):
            self.call(plan_sha=forged)
        self.assertEqual(before,set(self.f.jobs.iterdir()))

    def test_replacing_original_glb_decisions_or_atlas_during_proposal_is_held(self):
        for file in (self.f.original/"payload.glb", self.decisions, self.analysis/"atlas.html"):
            previous=file.read_bytes()
            before=set(self.f.jobs.iterdir())
            file.write_bytes(previous+b" ")
            try:
                with self.assertRaisesRegex(ValueError,r"^HOLD_"):
                    self.call()
            finally:
                file.write_bytes(previous)
            self.assertEqual(before,set(self.f.jobs.iterdir()))

    def test_changed_source_after_proposal_bytes_blocks_commit_marker(self):
        f=self.f
        before=set(f.jobs.iterdir())
        original=f.original/"payload.glb"
        saved=original.read_bytes()
        def replace():
            if any(f.jobs.glob("retopo-proposal-*/proposal.json")):
                original.write_bytes(saved+b"X")
        try:
            with self.assertRaisesRegex(ValueError,r"^HOLD_"):
                self.call(check=replace)
        finally:
            original.write_bytes(saved)
        self.assertEqual(before,set(f.jobs.iterdir()))


def png_test_image(alpha_offset=None):
    size=48,24
    if alpha_offset is None:
        image=Image.new("RGB",size,(38,45,63))
    else:
        image=Image.new("RGBA",size,(0,0,0,0))
        for x in range(alpha_offset,alpha_offset+4):
            for y in range(6,12):
                image.putpixel((x,y),(171,73,34,144))
    out=BytesIO()
    image.save(out,format="PNG")
    return out.getvalue()


def review_inputs():
    front=png_test_image()
    regions=[("eye_a","EYE",3,[{"region":"n0:m0:p0:c0","faces":[1,4]},
                                 {"region":"n1:m1:p0:c0","faces":[1]}]),
             ("eye_b","EYE",19,[{"region":"n0:m0:p0:c1","faces":[8]}]),
             ("mouth","MOUTH",35,[{"region":"n0:m0:p0:c0","faces":[2,3]}])]
    candidates=[{"id":key,"label":label,"title":key,"regions":spans,"mask_png":png_test_image(offset)}
                for key,label,offset,spans in regions]
    return front,candidates,sha256(b"independent analysis").hexdigest(),sha256(b"independent snapshot").hexdigest()


class IndependentPage(unittest.TestCase):
    def test_two_region_names_cannot_launder_duplicate_part_local_face(self):
        from p06.review_page import render_review
        front,areas,analysis,snapshot=review_inputs()
        areas[1]["regions"]=[{"region":"n0:m0:p0:c8","faces":[1]}]
        with self.assertRaisesRegex(ValueError,"HOLD_"):
            render_review(front,areas,analysis,snapshot)

    def test_wrong_label_corrupt_png_and_invalid_pins_refused(self):
        from p06.review_page import render_review
        front,areas,analysis,snapshot=review_inputs()
        for op in ("label","crc","pin"):
            with self.subTest(op=op):
                rows=copy.deepcopy(areas)
                if op=="label": rows[0]["label"]="MOUTH"
                if op=="crc":
                    raw=bytearray(rows[0]["mask_png"])
                    raw[-1]^=1
                    rows[0]["mask_png"]=bytes(raw)
                with self.assertRaisesRegex(ValueError,"HOLD_"):
                    render_review(front,rows,analysis if op!="pin" else "x"*64,snapshot)

    def test_embedded_masks_and_bindings_and_escaped_artist_title(self):
        import base64
        from p06.review_page import render_review
        front,areas,analysis,snapshot=review_inputs()
        areas[0]["title"]='Eye </script><img id="injected" src="https://asset.invalid">'
        raw=render_review(front,areas,analysis,snapshot)
        class Page(HTMLParser):
            active=None
            def __init__(self):
                super().__init__()
                self.images={}
                self.contents={"payload":[],"script":[]}
                self.csp=None
            def handle_starttag(self,tag,attrs):
                d=dict(attrs)
                if tag=="img": self.images[d.get("id",d.get("data-mask"))]=d["src"]
                if tag=="template" and d.get("id")=="payload": self.active="payload"
                if tag=="script": self.active="script"
                if tag=="meta" and d.get("http-equiv")=="Content-Security-Policy": self.csp=d["content"]
            def handle_endtag(self,tag):
                if tag in ("script","template"):self.active=None
            def handle_data(self,s):
                if self.active:self.contents[self.active].append(s)
        page=Page();page.feed(raw.decode())
        self.assertEqual(set(page.images),{"front","eye_a","eye_b","mouth"})
        seen={key:base64.b64decode(v.split(",",1)[1],validate=True) for key,v in page.images.items()}
        self.assertEqual(seen,{"front":front,**{r["id"]:r["mask_png"] for r in areas}})
        model=json.loads(base64.b64decode("".join(page.contents["payload"]),validate=True))
        self.assertEqual((model["analysis_sha256"],model["snapshot_sha256"]),(analysis,snapshot))
        self.assertEqual([r["regions"] for r in model["candidates"]],[r["regions"] for r in areas])
        script=sha256("".join(page.contents["script"]).encode()).digest()
        self.assertIn("sha256-"+base64.b64encode(script).decode(),page.csp)
        self.assertIn("connect-src 'none'",page.csp)


def independent_browser_probe(root):
    """Opt-in offline Chromium replay using three reviewer-owned synthetic masks."""
    from playwright.sync_api import sync_playwright
    from p06.review_page import render_review
    front,areas,analysis,snapshot=review_inputs()
    sheet=root/"synthetic.html"
    sheet.write_bytes(render_review(front,areas,analysis,snapshot))
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,args=["--disable-background-networking","--disable-extensions"])
        ctx=browser.new_context(offline=True,accept_downloads=True)
        page=ctx.new_page()
        errors=[]; urls=[]; downloaded=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("request",lambda r:urls.append(r.url))
        page.on("download",lambda d:downloaded.append(d))
        page.goto(sheet.as_uri())
        page.wait_for_function("document.documentElement.dataset.ready === 'yes'")
        assert page.locator("#save").is_disabled() and not downloaded
        for key in ("mouth","eye_b","front","eye_a","all"):
            page.locator(f'[data-view="{key}"]').click()
            assert page.locator("#save").is_disabled() and not downloaded
            visible=page.locator("img[data-mask]:visible").count()
            assert visible==({"front":0,"all":3}.get(key,1))
        page.locator('#reject-all').click()
        page.locator('#confirm-all').click()
        page.locator('[data-area="eye_b"] [data-choice="clear"]').click()
        page.locator('[data-area="mouth"] [data-choice="reject"]').click()
        assert not downloaded
        with page.expect_download() as event:
            page.locator("#save").click()
        saved=root/"download.json"; event.value.save_as(saved)
        assert event.value.suggested_filename=="semantic-decisions.json"
        assert page.locator("#save").is_disabled()
        data=json.loads(saved.read_bytes())
        expected=[]
        for item in (areas[0],areas[2]):
            choice="confirm" if item["id"]=="eye_a" else "reject"
            expected.extend([decision(s["region"], item["label"], s["faces"],choice=choice,
                                      loops=["eye_loop"] if choice=="confirm" else [])
                             for s in item["regions"]])
        assert data=={"schema":"semantic-decisions/v1","analysis_sha256":analysis,"snapshot_sha256":snapshot,
                      "regions":expected,"symmetry":[]}
        assert len(downloaded)==1 and not errors and urls==[sheet.as_uri()]
        version=browser.version
        ctx.close();browser.close()
    return {"engine": "isolated Chromium "+version,"external_requests":0,"auto_downloads":0,
            "user_click_downloads":1,"confirmed_spans":2,"rejected_spans":1,"neutral_candidates":1}


class IndependentSheetBinding(unittest.TestCase):
    def setUp(self):
        from p05.pipeline import analyze
        from p05.tests.fixture import fixture
        from p06.sheet import prepare

        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.args=fixture(self.root)
        self.analysis=analyze(*self.args)
        ab=(self.analysis/"analysis.json").read_bytes()
        self.pin=sha256(ab).hexdigest()
        self.snap=json.loads(ab)["snapshot_sha256"]
        self.seeds=self.root/"seeds.json"
        def mark(key,label,x0,x1):
            return {"id":key,"title":key,"label":label,"polygon":[[x0,0],[x1,0],[x1,48],[x0,48]],
                    "holes":[],"min_fraction":.60}
        self.spec={"schema":"facial-projection-seeds/v1","analysis_sha256":self.pin,"snapshot_sha256":self.snap,
                   "camera":{"direction":"+Z","bounds":[-2.2,-1.2,2.2,1.2],"width":88,"height":48},
                   "marks":[mark("eye_a","EYE",0,42),mark("mouth","MOUTH",46,88)]}
        self.seeds.write_text(json.dumps(self.spec),encoding="utf8")
        self.sheet=prepare(*self.args,self.analysis,self.pin,self.seeds)
        self.sheet_pin=sha256((self.sheet/"manifest.json").read_bytes()).hexdigest()
        rows=json.loads((self.sheet/"proposals.json").read_bytes())["candidates"]
        self.expected={row["id"]:row["regions"] for row in rows}
        self.choices=self.root/"choices.json"
        self.doc={"schema":"semantic-decisions/v1","analysis_sha256":self.pin,"snapshot_sha256":self.snap,
                  "symmetry":[],"regions":[decision(self.expected["eye_a"][0]["region"],"EYE",[0],loops=["eye_loop"]),
                                           decision(self.expected["mouth"][0]["region"],"MOUTH",[0],choice="reject")]}
        self.choices.write_text(json.dumps(self.doc),encoding="utf8")

    def accept(self, *, sheet_pin=None, check=None):
        from p06.sheet import review_from_sheet
        return review_from_sheet(*self.args,self.analysis,self.pin,self.seeds,self.sheet,
                                 sheet_pin or self.sheet_pin,self.choices,check=check)

    def test_pixel_ownership_becomes_exact_P05_choices_without_auto_acceptance(self):
        report=json.loads((self.sheet/"proposals.json").read_bytes())
        self.assertEqual(report["artist_decisions"],[])
        self.assertEqual(report["status"],"AWAITING_ARTIST")
        self.assertIs(report["authorizes_execution"],False)
        self.assertEqual(self.expected,{"eye_a":[{"region":"n0:m0:p0:c0","faces":[0]}],
                                        "mouth":[{"region":"n1:m1:p0:c0","faces":[0]}]})
        self.assertTrue(all(row["visible_pixels"]>3 for row in report["candidates"]))
        output=self.accept()
        plan=json.loads((output/"plan.json").read_bytes())
        self.assertEqual(plan["regions"],self.doc["regions"])
        self.assertIs(plan["authorizes_execution"],False)
        self.assertEqual(plan["decisions_sha256"],sha256(self.choices.read_bytes()).hexdigest())
        receipt=json.loads((output.parent/"sheet-receipt.json").read_bytes())
        self.assertEqual(receipt["sheet_manifest_sha256"],self.sheet_pin)
        self.assertEqual(receipt["semantic_plan_sha256"],sha256((output/"plan.json").read_bytes()).hexdigest())
        self.assertEqual(receipt["seeds_sha256"],sha256(self.seeds.read_bytes()).hexdigest())
        binding=json.loads((output.parent/"binding.json").read_bytes())
        self.assertEqual(binding,{path:sha256((output.parent/path).read_bytes()).hexdigest() for path in binding})

    def test_cli_end_to_end_and_preview_dependency_isolation(self):
        run,original,reports,epin,out=self.args
        shared={"run":run,"original":original,"reports":reports,"evidence-sha":epin,
                "out-root":out,"analysis":self.analysis,"analysis-sha":self.pin}
        def cli(command, flags, *, stdlib=False):
            args=[sys.executable,"-B"]
            if stdlib: args.append("-S")
            args.extend(["-m","p06",command])
            for k,v in {**shared,**flags}.items():
                args.extend(["--"+k,str(v)])
            result=subprocess.run(args,cwd=P06.parent,capture_output=True,text=True,check=False,timeout=20)
            content=result.stdout+result.stderr
            self.assertNotIn(self.root.name,content)
            return result.returncode,json.loads(content)
        before=set(out.iterdir())
        code,rejected=cli("prepare",{"seeds":self.seeds},stdlib=True)
        self.assertEqual((code,rejected["reason"]),(2,"HOLD_PREVIEW_DEPENDENCIES"))
        self.assertEqual(set(out.iterdir()),before)
        code,prepared=cli("prepare",{"seeds":self.seeds})
        self.assertEqual(code,0,prepared)
        sheet=out/prepared["job"]
        self.assertEqual(prepared["sha256"],sha256((sheet/"manifest.json").read_bytes()).hexdigest())
        code,checked=cli("review-sheet",{"sheet":sheet,"sheet-sha":prepared["sha256"],"decisions":self.choices,
                                          "seeds":self.seeds})
        self.assertEqual(code,0,checked)
        approved=out/checked["job"]
        self.assertEqual(checked["sha256"],sha256((approved/"plan.json").read_bytes()).hexdigest())
        code,proposed=cli("propose",{"decisions":self.choices,"plan":approved,"plan-sha":checked["sha256"]},
                          stdlib=True)
        self.assertEqual(code,0,proposed)
        final=(out/proposed["job"]/"proposal.json").read_bytes()
        self.assertEqual(proposed["sha256"],sha256(final).hexdigest())
        data=json.loads(final)
        self.assertEqual(data["input_pins"]["semantic_plan_sha256"],checked["sha256"])
        self.assertIs(data["authorizes_execution"],False)

    def test_tampered_view_and_self_rehashed_manifest_fail_closed(self):
        root=self.args[-1]
        before=set(root.iterdir())
        file=self.sheet/"review.html"
        file.write_bytes(file.read_bytes().replace(b'id="front"',b'id="other-front"',1))
        with self.assertRaisesRegex(ValueError,"HOLD_"):
            self.accept()
        listing=self.sheet/"manifest.json"
        m=json.loads(listing.read_bytes())
        m["files"]["review.html"]=sha256(file.read_bytes()).hexdigest()
        listing.write_text(json.dumps(m),encoding="utf8")
        with self.assertRaisesRegex(ValueError,"HOLD_"):
            self.accept(sheet_pin=sha256(listing.read_bytes()).hexdigest())
        self.assertEqual(before,set(root.iterdir()))

    def test_saved_mask_pixels_and_preview_match_independent_source_projection(self):
        import base64
        class Images(HTMLParser):
            def __init__(self):
                super().__init__();self.data={}
            def handle_starttag(self,tag,attrs):
                if tag=="img":
                    d=dict(attrs)
                    self.data[d.get("id",d.get("data-mask"))]=base64.b64decode(d["src"].split(",",1)[1])
        parser=Images()
        parser.feed((self.sheet/"review.html").read_text(encoding="utf8"))
        report=json.loads((self.sheet/"proposals.json").read_bytes())
        points={"eye_a":[(4,44),(24,44),(4,4)],"mouth":[(84,44),(84,4),(64,44)]}
        self.assertEqual(report["front_sha256"],sha256(parser.data["front"]).hexdigest())
        front=Image.open(BytesIO(parser.data["front"])).convert("RGB")
        preview=Image.open(self.sheet/"preview.png").convert("RGB")
        masks={}
        for candidate in report["candidates"]:
            name=candidate["id"]; blob=parser.data[name]
            self.assertEqual(candidate["mask_sha256"],sha256(blob).hexdigest())
            masks[name]=Image.open(BytesIO(blob)).convert("RGBA")
            oracle={(x,y) for y in range(48) for x in range(88)
                    if min(weights(points[name],x+.5,y+.5))>=0}
            self.assertEqual(candidate["visible_pixels"],len(oracle))
            self.assertEqual(oracle,{(x,y) for y in range(48) for x in range(88)
                                     if masks[name].getpixel((x,y))[3]})
        for y in range(48):
            for x in range(88):
                expected=front.getpixel((x,y))
                for layer in masks.values():
                    *rgb,alpha=layer.getpixel((x,y))
                    expected=tuple((v*alpha+b*(255-alpha)+127)//255 for v,b in zip(rgb,expected))
                self.assertEqual(preview.getpixel((x,y)),expected)

    def test_equal_face_numbers_in_separate_parts_cannot_be_swapped(self):
        bad=copy.deepcopy(self.doc)
        one,two=bad["regions"]
        one["region"],two["region"]=two["region"],one["region"]
        self.choices.write_text(json.dumps(bad),encoding="utf8")
        with self.assertRaisesRegex(ValueError,r"^HOLD_"):
            self.accept()

    def test_multi_span_candidate_requires_the_whole_eye_or_rejection(self):
        from p06.sheet import prepare
        self.spec["marks"]=self.spec["marks"][:1]
        self.spec["marks"][0]["polygon"]=[[0,0],[88,0],[88,48],[0,48]]
        self.seeds.write_text(json.dumps(self.spec),encoding="utf8")
        self.sheet=prepare(*self.args,self.analysis,self.pin,self.seeds)
        self.sheet_pin=sha256((self.sheet/"manifest.json").read_bytes()).hexdigest()
        self.doc["regions"]=self.doc["regions"][:1]
        self.choices.write_text(json.dumps(self.doc),encoding="utf8")
        with self.assertRaisesRegex(ValueError,r"^HOLD_PARTIAL_CANDIDATE"):
            self.accept()

    def test_sheet_substitution_during_final_P05_reproduction_refuses_publication(self):
        file=self.sheet/"review.html"
        root=self.args[-1]
        previous=file.read_bytes()
        before=set(root.iterdir())
        changed=False
        def alter_only_after_checked_choices_are_frozen():
            nonlocal changed
            if not changed and any(root.glob("choice-input-*/choices.json")):
                changed=True
                file.write_bytes(previous + b"<!-- changed review -->")
        try:
            with self.assertRaisesRegex(ValueError,r"^HOLD_"):
                self.accept(check=alter_only_after_checked_choices_are_frozen)
        finally:
            file.write_bytes(previous)
        self.assertTrue(changed)
        self.assertEqual(before,set(root.iterdir()))


