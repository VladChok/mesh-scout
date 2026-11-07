"""Optional local Playwright QA using an isolated Chrome profile and only a synthetic P04-like job."""
import argparse
import json
from pathlib import Path
import tempfile
from p05.pipeline import analyze, review_plan
from p05.seal import sha
from p05.tests.fixture import fixture


def exercise(executable, *, screenshot=None):
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory(prefix="p05-atlas-") as temp:
        root=Path(temp)
        job=fixture(root)
        folder=analyze(*job)
        atlas=folder/"atlas.html"
        a=json.loads((folder/"analysis.json").read_bytes())
        regions=a["structure"]["regions"]
        assert len(regions)==2
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=executable,headless=True, args=["--disable-extensions","--disable-background-networking"])
            ctx=browser.new_context(accept_downloads=True,viewport={"width":1220,"height":940},offline=True)
            page=ctx.new_page()
            problems=[]; requests=[]
            page.on("pageerror",lambda e:problems.append(str(e)))
            page.on("request",lambda q:requests.append(q.url))
            page.goto(atlas.as_uri())
            assert page.locator("#mesh").get_attribute("data-drawn")=="2"
            page.locator("#edges").check()
            page.locator("#overlay").select_option("X")
            assert "Бирюзовый" in page.locator("#legend").inner_text()
            page.locator("#view").select_option("back")
            page.locator("#view").select_option("front")
            page.locator("#artist summary").click()
            page.locator("#addPair").click()
            assert "Сначала" in page.locator("#msg").inner_text()
            # Hit the interior of the owned left triangle, never an overlapping/shared edge.
            page.locator("#faceMode").check()
            canvas=page.locator("#mesh")
            b=canvas.bounding_box()
            canvas.click(position={"x":b["width"]*.22,"y":b["height"]*.55})
            assert "1 отмечено" in page.locator("#picked").inner_text()
            page.locator("#label").select_option("EYE");page.locator("#loop").check()
            page.locator("#add").click();assert page.locator("#save").is_enabled()
            page.locator("#undo").click();assert page.locator("#save").is_disabled()
            page.locator("#faceMode").uncheck()
            for idx in ("0","1"):
                page.locator("#region").select_option(idx)
                assert "Глаз" in page.locator("#hyp").inner_text()
                page.locator("#isolate").check()
                assert canvas.get_attribute("data-drawn")=="1"
                page.locator("#add").click()
            # Record one negative alternative and an explicit X-axis pair. Neither triggers model edits.
            page.locator("#label").select_option("CLOTHING");page.locator("#choice").select_option("reject")
            page.locator("#add").click()
            page.locator("#pair").select_option(label=next(t for t in page.locator("#pair option").all_text_contents() if t.startswith("X ")))
            page.locator("#addPair").click()
            page.locator("#isolate").uncheck()
            if screenshot: page.screenshot(path=str(screenshot),full_page=True)
            with page.expect_download() as pending:
                page.locator("#save").click()
            target=root/"decisions.json"
            pending.value.save_as(target)
            d=json.loads(target.read_bytes())
            assert len(d["regions"])==3 and d["regions"][-1]["decision"]=="reject"
            assert len(d["symmetry"])==1 and d["symmetry"][0]["axis"]=="X"
            out=review_plan(*job,folder,sha((folder/"analysis.json").read_bytes()),target)
            p=json.loads((out/"plan.json").read_bytes())
            assert not p["authorizes_execution"] and p["retopology"]=="NOT_RUN"
            assert requests==[atlas.as_uri()] and not problems,(requests,problems)
            version=browser.version
            ctx.close();browser.close()
    return dict(result="PASS",browser=version,nonlocal_page_requests=0,geometry_mutations=0,
                bounds="owned fixture / isolated headless Chrome",region_decisions=3,pair_decisions=1)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--chrome",required=True);parser.add_argument("--screenshot",type=Path)
    args=parser.parse_args()
    print(json.dumps(exercise(args.chrome,screenshot=args.screenshot)))
