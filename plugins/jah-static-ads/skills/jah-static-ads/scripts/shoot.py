"""The photoshoot route for jah-static-ads: make the picture, compare it with the real thing, and record a person's yes.

  generate               a new picture from your own reference material (the default: one per shape in settings)
  generate --master      ONE master picture first; after its yes, generate --variants makes the other shapes from it
  generate --person-pass step two for a real person: the picked design, then the person's own photo, match the photo exactly
  generate --edit        a hook test edit of an approved picture: one reference, a keep-list, version 1 left untouched
  likeness               the side-by-side check of a picture against the real thing, and a person's yes
  box                    where the whole product sits in a generated picture

Every attempt and every failed word check is counted in the idea's likeness.json, so the caps are real.
"""
from __future__ import annotations

import json
from pathlib import Path

import advertiser
import engines
import refs
import rules
import wsfiles

ITEMS = ("scene", "shape", "label_text", "words", "logo", "colours", "hands", "face", "claims")
TEXT_ITEMS = ("label_text", "words")
PERSON_TRIES = 2


def A():
    import ads
    return ads


def likeness_path(client: Path, iid: str) -> Path:
    return wsfiles.at(client, f"creative/{iid}/likeness.json")


def load_likeness(client: Path, iid: str) -> dict:
    p = likeness_path(client, iid)
    return json.loads(p.read_text()) if p.exists() else {"attempts": []}


def save_likeness(client: Path, iid: str, lk: dict):
    p = likeness_path(client, iid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(lk, indent=2) + "\n")


def make_compare(ref_paths: list, gens: list, out: Path, n: int):
    """One picture: the real reference material on the left, the new picture on the right. Open it and compare."""
    left = "".join(f'<figure><img src="{r.as_uri()}"><figcaption>REAL reference: {r.name}</figcaption></figure>' for r in ref_paths[:3])
    one = len(ref_paths) <= 1
    lw, lcols, lmax = (460, "1fr", 900) if one else (900, "1fr 1fr", 440)
    imgs = "".join(f'<img src="{g.as_uri()}">' for g in gens)
    page = (f'<!doctype html><meta charset="utf-8"><style>body{{margin:0;background:#222;color:#fff;font:700 22px Arial,sans-serif;width:1800px;height:1000px;display:flex;gap:20px;padding:20px;box-sizing:border-box}}'
            f'.l{{width:{lw}px;display:grid;grid-template-columns:{lcols};gap:16px;align-content:start}}figure{{margin:0}}figure img{{width:100%;max-height:{lmax}px;object-fit:contain;background:#333}}'
            f'.r{{flex:1;text-align:center}}.r img{{height:880px;max-width:48%;object-fit:contain;background:#333;margin:0 6px}}figcaption{{padding:6px 0;font-size:20px}}</style>'
            f'<body><div class="l">{left or "<p>No real reference on file: check the scene, hands, words and claims.</p>"}</div><div class="r">{imgs}<div>NEW, attempt {n}: read every word, then compare with the real thing.</div></div></body>')
    tmp = out.with_suffix(".html")
    tmp.write_text(page)
    A().screenshot(tmp, out, 1800, 1000)
    tmp.unlink()


def _person_refs(client: Path, pack: dict, adv: dict, name: str) -> list:
    """The person's own reference photos: from the pack (person.name) and from advertiser.json people[].references."""
    out = [e["file"] for e in pack.get("photos", []) if (e.get("person") or {}).get("name") and rules.slug(e["person"]["name"]) == rules.slug(name)]
    entry = advertiser.may_appear(adv, name) or {}
    out += [r for r in entry.get("references") or [] if r not in out]
    return out


def _run(client, chain, env, cfg, job, out, io, yes, iid, detail=False):
    a = A()
    try:
        res = engines.generate(client, chain, env, cfg, job, out, io, yes, iid, detail=detail)
    except engines.NeedYes as e:
        return None, str(e)
    except (engines.OverCap, engines.AllFailed, engines.Uncertain) as e:
        raise a.Fail(str(e))
    for entry in res["log"]:
        print(f"fallback: {entry['engine']} {entry['kind']}: {entry['why']}")
    print(f"made   {wsfiles.rel(client, out)} with {res['engine']} ({res['model']}). {res['price']}")
    return res, ""


def _attempt_record(n, used, files, refs_used, fixes, kind):
    return {"n": n, "engine": used["engine"], "model": used["model"], "file": next(iter(files.values())), "files": files, "refs": refs_used,
            "fixes": fixes, "status": "needs_check", "items": {}, "confirmed_by": "", "kind": kind}


def _finish(client, p, c, lk, att, files, ref_paths, n):
    a = A()
    guessed = []
    if a.person_box_needed(c):          # a first guess at where the person is, so the words can be kept off them. It is checked by eye.
        import checks
        for key, rel in files.items():
            if not checks.boxes_of((att.get("box") or {}).get(key)):
                found = checks.find_subject(wsfiles.at(client, rel))
                if found:
                    att.setdefault("box", {})[key] = found if len(found) > 1 else found[0]
                    guessed.append(key)
    save_likeness(client, c["id"], lk)
    wide = files.get("4x5") or att["file"]
    c["photo"], c["photo_source"] = wide, "ai"
    use_tall = (c.get("shot") or {}).get("use_tall")
    c["photo_by_size"] = ({s2: files["9x16"] for s2 in a.SIZES} if use_tall else {"9x16": files["9x16"]}) if "9x16" in files else {}
    p.write_text(json.dumps(c, indent=2) + "\n")
    cmp_out = wsfiles.at(client, f"creative/{c['id']}/compare-{n}.png")
    try:
        make_compare(ref_paths, [wsfiles.at(client, f) for f in files.values()], cmp_out, n)
        print(f"open   {wsfiles.rel(client, cmp_out)}  (real material on the left, new pictures on the right)")
    except a.Fail as e:
        print("note: no side-by-side picture:", e)
    if a.person_box_needed(c):
        todo = [k for k in files if k not in guessed and not (att.get("box") or {}).get(k)]
        if guessed:
            print(f"boxes  guessed where the person is in the {' and '.join(guessed)} picture. Look at it: ads.py box --idea {c['id']} --size {guessed[0]} --auto "
                  "draws the frames on the picture. They must cover the head, face, hands and body.")
        if todo:
            print(f"boxes  mark where the person is in the {' and '.join(todo)} picture: {a.box_command(c['id'], todo[0])}")
    print(f"next   read every word in the picture, check {', '.join(ITEMS)}, then: ads.py likeness --idea {c['id']} --attempt {n} --pass   "
          "(or --fail scene,words,...)")


def cmd_generate(a):
    ads = A()
    client = Path(a.client)
    env = engines.load_env(client / ".env")
    io = ads.IO_FACTORY()
    cfg = engines.load_cfg(client)
    pack = refs.update_pack(client)
    paths = ads.concept_paths(client, a.idea)
    if not paths:
        raise ads.Fail("no concepts. Run plan first.")
    made = 0
    for p in paths:
        c = json.loads(p.read_text())
        iid = c["id"]
        shot = c.get("shot") or {}
        if c.get("variant_of") and not getattr(a, "edit", False):
            print(f"skip   {iid}: a variant uses the picture of {c['variant_of']} (a hook test changes only the words; use --edit to change the picture)")
            continue
        if getattr(a, "edit", False):
            if not c.get("variant_of"):
                raise ads.Fail(f"{iid}: --edit is for a variant (a hook test) of an approved idea")
            rc = _edit(client, p, c, pack, env, cfg, io, a)
            if rc:
                return rc
            made += 1
            continue
        if not shot.get("scene") and not shot.get("refs"):
            print(f"skip   {iid}: no shot to generate ({c.get('photo_source') or 'no photo'})")
            continue
        if c.get("photo_source") == "client" and not a.redo:
            print(f"skip   {iid}: uses your own photo")
            continue
        bad = refs.pack_problems(pack) if shot.get("refs") else []
        if bad:
            raise ads.Fail("the reference pack is not finished: " + "; ".join(bad[:3]) + ". Run: ads.py refs")
        adv = ads.refuse_checks(client, c, pack)
        lk = load_likeness(client, iid)
        att = lk["attempts"]
        if getattr(a, "person_pass", False):
            rc = _person_pass(client, p, c, lk, pack, adv, env, cfg, io, a)
            if rc:
                return rc
            made += 1
            continue
        if getattr(a, "variants", False):
            rc = _variants(client, p, c, lk, env, cfg, io, a)
            if rc:
                return rc
            made += 1
            continue
        if att and att[-1]["status"] == "needs_check":
            cmp_rel = wsfiles.rel(client, wsfiles.at(client, f"creative/{iid}/compare-{att[-1]['n']}.png"))
            raise ads.Fail(f"{iid}: attempt {att[-1]['n']} has not been checked yet. Open {cmp_rel}, then run likeness.")
        if att and att[-1]["status"] == "confirmed":
            print(f"ok     {iid}: attempt {att[-1]['n']} is approved. An approved picture is never re-run: make a new idea or a variant to try another.")
            continue
        if att and att[-1]["status"] == "passed" and not a.redo:
            print(f"ok     {iid}: attempt {att[-1]['n']} already passed. Use --redo to make another.")
            continue
        if len(att) >= 1 + int(cfg["redos"]):
            raise ads.Fail(f"{iid}: {len(att)} attempts and none passed. Stop. Use a real photo for this ad, or change the shot.")
        fixes = []
        if att and att[-1]["status"] == "failed":
            fixes = [f"{k.replace('_', ' ')} did not match the reference" for k, v in att[-1]["items"].items() if v == "fail"]
            if att[-1].get("note"):
                fixes.append(att[-1]["note"])
        drop = int(lk.get("text_fails", 0)) >= 2
        if drop:
            print(f"note   {iid}: the words failed the check twice, so this picture has no words at all. Every word is set in code.")
        n = len(att) + 1
        chain = engines.build_chain(env, cfg, io, first=a.engine)
        person = shot.get("person") or {}
        design_only = person.get("type") == "real" and person.get("stand_in")
        use_shot = dict(shot)
        if design_only:     # step one of a real person: a described stand-in, and the person's photos are not sent yet
            mine = set(_person_refs(client, pack, adv, person.get("name", "")))
            use_shot["refs"] = [r for r in shot.get("refs") or [] if r not in mine]
            print(f"{iid}: step one of two: the layout with a described stand-in. {person.get('name')}'s photo is not sent yet.")
        if getattr(a, "master", False) or shot.get("master"):
            ratios = [list(cfg["gen_aspects"])[0]]
            print(f"{iid}: ONE master picture first ({ratios[0]}). After its yes, run generate --variants for the other shapes.")
        else:
            ratios = ["9:16"] if shot.get("use_tall") else list(cfg["gen_aspects"])
        print(f"{iid}: attempt {n} of {1 + int(cfg['redos'])}. Engines: {' > '.join(chain) or 'none'}. Pictures: {', '.join(ratios)}")
        files, used, ref_paths = {}, None, []
        for ratio in ratios:
            key = ratio.replace(":", "x")
            prompt, ref_paths = refs.build_prompt(client, use_shot, pack, fixes, ratio=ratio, layout=c.get("layout", "photo"), drop_words=drop)
            out = wsfiles.at(client, f"creative/{iid}/source/attempt-{n}-{key}.png")
            res, need = _run(client, chain, env, cfg, {"prompt": prompt, "refs": ref_paths, "aspect": ratio}, out, io, a.yes, iid, detail=(n > 1))
            if res is None:
                print(f"Nothing made. {len(ratios)} picture(s) per attempt ({', '.join(ratios)}), so the price below counts for each.", need)
                return 2
            files[key] = wsfiles.rel(client, out)
            used = res
            chain = [res["engine"]] + [x for x in chain if x != res["engine"]]
        rec = _attempt_record(n, used, files, use_shot.get("refs") or [], fixes, "design" if design_only else ("master" if len(ratios) == 1 and not shot.get("use_tall") else "full"))
        att.append(rec)
        _finish(client, p, c, lk, rec, files, ref_paths, n)
        made += 1
    print(f"{made} picture(s) made.")
    return 0


def _variants(client, p, c, lk, env, cfg, io, a):
    """The other shapes, made from the approved master picture so the scene stays the same."""
    ads = A()
    att = lk["attempts"]
    if not att or att[-1]["status"] != "confirmed":
        raise ads.Fail(f"{c['id']}: --variants needs an approved master picture first (likeness --pass, then --confirm).")
    last = att[-1]
    master = wsfiles.at(client, last["file"])
    have = set(last.get("files") or {})
    todo = [r for r in cfg["gen_aspects"] if r.replace(":", "x") not in have]
    if not todo:
        print(f"ok     {c['id']}: every shape is made already")
        return 0
    chain = engines.build_chain(env, cfg, io, first=a.engine)
    files = dict(last["files"])
    for ratio in todo:
        key = ratio.replace(":", "x")
        prompt = refs.edit_prompt(ratio, ["the whole scene", "the subject, its pose and its light", "every color", "the empty areas for the words"],
                                  f"re-compose image 1 for a {ratio} frame")
        out = wsfiles.at(client, f"creative/{c['id']}/source/attempt-{last['n']}-{key}.png")
        res, need = _run(client, chain, env, cfg, {"prompt": prompt, "refs": [master], "aspect": ratio}, out, io, a.yes, c["id"])
        if res is None:
            print("Nothing made.", need)
            return 2
        files[key] = wsfiles.rel(client, out)
    last["files"], last["status"], last["confirmed_by"] = files, "needs_check", ""
    last["kind"] = "master+variants"
    _finish(client, p, c, lk, last, files, [master], last["n"])
    return 0


def _person_pass(client, p, c, lk, pack, adv, env, cfg, io, a):
    """Step two of a real person: the picked design first, the person's real photo second, an instruction to match the photo."""
    ads = A()
    person = (c.get("shot") or {}).get("person") or {}
    name = person.get("name", "")
    if person.get("type") != "real" or not name:
        raise ads.Fail(f"{c['id']}: --person-pass is for a real person listed in advertiser.json people (shot.person type real)")
    att = lk["attempts"]
    design = next((x for x in reversed(att) if x.get("kind") == "design" and x["status"] == "confirmed"), None)
    if not design:
        waiting = next((x for x in reversed(att) if x.get("kind") == "design" and x["status"] == "passed"), None)
        if waiting:
            raise ads.Fail(f"{c['id']}: pick a design first. Attempt {waiting['n']} passed the check but nobody has said yes to it. "
                           f"Show {name} the stand-in inside the finished ad: ads.py render --idea {c['id']} --preview (it saves <size>.preview.png, "
                           f"marked PREVIEW, STAND-IN). After their yes: ads.py likeness --idea {c['id']} --attempt {waiting['n']} --confirm \"{name}\"")
        raise ads.Fail(f"{c['id']}: pick a design first. Make the layout with a described stand-in (generate), check it (likeness --pass), look at it "
                       f"inside the finished ad (ads.py render --idea {c['id']} --preview), and confirm the one you pick.")
    tries = [x for x in att if x.get("kind") == "person"]
    if len(tries) >= PERSON_TRIES:
        raise ads.Fail(f"{c['id']}: {PERSON_TRIES} tries to match {name} and none was approved. Stop: use a real photo of {name} for this ad.")
    if not lk.get("photo_send_ok"):
        if not a.photo_ok:
            print(f"ASK ONCE: {name}'s own photo is about to be sent to an image service. Ask {name}. After their yes, run again with --photo-ok \"{name}\".")
            return 2
        if rules.slug(a.photo_ok) != rules.slug(name) and not advertiser.is_own(adv):
            raise ads.Fail(f"only {name} can say yes to sending {name}'s photo. Run again with --photo-ok \"{name}\" after they agree.")
        lk["photo_send_ok"] = a.photo_ok
    mine = [wsfiles.at(client, r) for r in _person_refs(client, pack, adv, name)]
    mine = [m for m in mine if m.exists()]
    if not mine:
        raise ads.Fail(f"{c['id']}: no reference photo of {name}. Add one to the photos folder with person.name \"{name}\", or list it in people[].references.")
    for m in mine:
        refs.check_own_material(client, m)
    chain = engines.build_chain(env, cfg, io, first=a.engine)
    n = len(att) + 1
    files, used = {}, None
    for key, rel in design["files"].items():
        ratio = key.replace("x", ":")
        out = wsfiles.at(client, f"creative/{c['id']}/source/attempt-{n}-{key}.png")
        job = {"prompt": refs.person_pass_prompt(ratio, name), "refs": [wsfiles.at(client, rel), mine[0]], "aspect": ratio}
        res, need = _run(client, chain, env, cfg, job, out, io, a.yes, c["id"], detail=True)
        if res is None:
            print("Nothing made.", need)
            return 2
        files[key] = wsfiles.rel(client, out)
        used = res
    rec = _attempt_record(n, used, files, [design["file"], wsfiles.rel(client, mine[0])], [], "person")
    rec["person"] = name
    att.append(rec)
    _finish(client, p, c, lk, rec, files, [mine[0]], n)
    print(f"only {name} judges the likeness: show them the compare picture; their yes is: likeness --idea {c['id']} --attempt {n} --confirm \"{name}\"")
    return 0


def _edit(client, p, c, pack, env, cfg, io, a):
    """A hook test that changes the picture: one reference (the approved version 1), an explicit keep-list, version 1 untouched."""
    ads = A()
    ed = c.get("edit") or {}
    keep = [str(k) for k in ed.get("keep") or [] if str(k).strip()]
    if not keep or not ed.get("change"):
        raise ads.Fail(f"{c['id']}: an edit needs edit.keep (what must stay exactly) and edit.change (the one thing to change)")
    parent = load_likeness(client, c["variant_of"])["attempts"]
    if not parent or parent[-1]["status"] != "confirmed":
        raise ads.Fail(f"{c['id']}: the picture of {c['variant_of']} is not approved yet. Approve version 1 first.")
    v1 = parent[-1]
    lk = load_likeness(client, c["id"])
    att = lk["attempts"]
    if att and att[-1]["status"] == "confirmed":
        print(f"ok     {c['id']}: the edit is approved. An approved picture is never re-run.")
        return 0
    # An edit sends the approved picture out again, so today's rules are checked again first: the person in version 1 may have
    # left the people list, or AI pictures of people may be switched off since it was approved. The change itself is checked too.
    for src in [json.loads(q.read_text()) for q in ads.concept_paths(client, c["variant_of"])] + [c]:
        ads.refuse_checks(client, src, pack)
    rules.check_scene_text({"scene": str(ed["change"])}, rules.ai_rules(client))
    if att and att[-1]["status"] == "needs_check":
        raise ads.Fail(f"{c['id']}: attempt {att[-1]['n']} has not been checked yet.")
    if len(att) >= 1 + int(cfg["redos"]):
        raise ads.Fail(f"{c['id']}: {len(att)} edits and none passed. Stop.")
    chain = engines.build_chain(env, cfg, io, first=a.engine)
    n = len(att) + 1
    files, used = {}, None
    for key, rel in v1["files"].items():
        ratio = key.replace("x", ":")
        out = wsfiles.at(client, f"creative/{c['id']}/source/edit-{n}-{key}.png")
        res, need = _run(client, chain, env, cfg, {"prompt": refs.edit_prompt(ratio, keep, str(ed["change"])), "refs": [wsfiles.at(client, rel)], "aspect": ratio},
                         out, io, a.yes, c["id"])
        if res is None:
            print("Nothing made.", need)
            return 2
        files[key] = wsfiles.rel(client, out)
        used = res
    rec = _attempt_record(n, used, files, [v1["file"]], [], "edit")
    att.append(rec)
    c.pop("variant_photo", None)
    c["own_picture"] = True
    _finish(client, p, c, lk, rec, files, [wsfiles.at(client, v1["file"])], n)
    return 0


def cmd_likeness(a):
    ads = A()
    client = Path(a.client)
    lk = load_likeness(client, a.idea)
    att = [x for x in lk["attempts"] if x["n"] == a.attempt]
    if not att:
        raise ads.Fail(f"{a.idea}: no attempt {a.attempt}. Run generate first.")
    x = att[0]
    if a.confirm:
        if x["status"] != "passed":
            raise ads.Fail("a person can confirm only an attempt that passed the check. Run likeness --pass first.")
        if x.get("kind") == "person" and rules.slug(a.confirm) != rules.slug(x.get("person", "")):
            raise ads.Fail(f"only {x.get('person')} judges a likeness of {x.get('person')}. Show them the compare picture and use their name.")
        x["status"], x["confirmed_by"] = "confirmed", a.confirm
        print(f"confirmed by {a.confirm}: {a.idea} attempt {a.attempt}")
    else:
        na = [s for s in (a.na or "").split(",") if s]
        failed = [s for s in (a.fail or "").split(",") if s]
        for s in na + failed:
            if s not in ITEMS:
                raise ads.Fail(f"unknown item '{s}'. Items: {', '.join(ITEMS)}")
        if not a.passed and not failed:
            raise ads.Fail("say --pass, or --fail <items>")
        if a.passed and failed:
            raise ads.Fail("--pass and --fail together make no sense")
        if a.passed:
            cpath = wsfiles.at(client, f"creative/{a.idea}/concept.json")
            if cpath.exists() and ads.person_box_needed(json.loads(cpath.read_text())):
                import checks
                missing = [k for k in (x.get("files") or {}) if not checks.boxes_of((x.get("box") or {}).get(k))]
                if missing:
                    raise ads.Fail(f"{a.idea}: before --pass, mark where the person is in the {' and the '.join(missing)} picture, so the words are kept off them. "
                                   + " ".join(f"Run: {ads.box_command(a.idea, k)}." for k in missing[:1]))
        x["items"] = {i: ("n/a" if i in na else "fail" if i in failed else "pass") for i in ITEMS}
        x["status"] = "failed" if failed else "passed"
        x["note"] = a.note or ""
        if any(f in TEXT_ITEMS for f in failed):
            lk["text_fails"] = int(lk.get("text_fails", 0)) + 1
            print(f"words failed the check {lk['text_fails']} time(s)." + (" From now on the picture has no words: they are set in code." if lk["text_fails"] >= 2 else ""))
        print(f"{a.idea} attempt {a.attempt}: {x['status']}")
        if failed:
            left = 1 + int(engines.load_cfg(client)["redos"]) - len(lk["attempts"])
            print(f"redo: {left} left. Run generate again (it adds what failed to the prompt)." if left > 0 else "no redos left: use a real photo for this ad.")
        else:
            if x.get("kind") == "design":
                print("next: this is the stand-in design, not the real person yet. Show it inside the finished ad with the words: "
                      "ads.py render --idea %s --preview (saves <size>.preview.png, marked PREVIEW, STAND-IN, never launched). "
                      "Only after the person says yes to that design: ads.py likeness --idea %s --attempt %d --confirm \"Their Name\"" % (a.idea, a.idea, a.attempt))
            else:
                print("next: show the person the compare picture. Only after they say yes: ads.py likeness --idea %s --attempt %d --confirm \"Their Name\"" % (a.idea, a.attempt))
    save_likeness(client, a.idea, lk)
    return 0


def cmd_box(a):
    """Record where the whole product sits in a generated picture, and draw it on the picture so you can check it by eye."""
    ads = A()
    import checks
    client = Path(a.client)
    lk = load_likeness(client, a.idea)
    if not lk["attempts"]:
        raise ads.Fail(f"{a.idea}: no picture yet. Run generate first.")
    x = next((t for t in lk["attempts"] if t["n"] == a.attempt), None) if a.attempt else lk["attempts"][-1]
    if not x:
        raise ads.Fail(f"{a.idea}: no attempt {a.attempt}")
    if a.size not in (x.get("files") or {}):
        raise ads.Fail(f"{a.idea}: attempt {x['n']} has no {a.size} picture")
    if not getattr(a, "auto", False) and not getattr(a, "box", None):
        raise ads.Fail("say where the subject is: --box x0,y0,x1,y1 (fractions of the picture), or --auto to guess it on a plain background")
    src = wsfiles.at(client, x["files"][a.size])
    if getattr(a, "auto", False):
        found = checks.find_subject(src)
        if not found:
            raise ads.Fail(f"{a.idea}: --auto could not tell the subject from the background in the {a.size} picture (it needs a plain background and Pillow). "
                           "Give the box yourself: --box x0,y0,x1,y1 in fractions of the picture, several boxes with ; between them.")
        boxes = found
    else:
        try:
            boxes = [[float(v) for v in part.split(",")] for part in str(a.box or "").split(";") if part.strip()]
        except ValueError:
            raise ads.Fail("--box wants 4 numbers: x0,y0,x1,y1 (several boxes: put ; between them)")
        if not boxes or not all(checks.box_valid(b) for b in boxes):
            raise ads.Fail("--box wants 4 numbers between 0 and 1 with x0<x1 and y0<y1 (several boxes: put ; between them). Or use --auto.")
    box = boxes[0] if len(boxes) == 1 else boxes
    x.setdefault("box", {})[a.size] = box
    save_likeness(client, a.idea, lk)
    w, h = checks.image_size(src)
    sc = 900.0 / h
    page = (f'<!doctype html><meta charset="utf-8"><body style="margin:0;background:#222"><div style="position:relative;width:{round(w * sc)}px;height:900px">'
            f'<img src="{src.as_uri()}" style="width:100%;height:100%">'
            + "".join(f'<div style="position:absolute;border:4px solid #f0f;box-sizing:border-box;left:{b[0] * 100:.2f}%;top:{b[1] * 100:.2f}%;'
                      f'width:{(b[2] - b[0]) * 100:.2f}%;height:{(b[3] - b[1]) * 100:.2f}%"></div>' for b in boxes) + '</div>')
    out = wsfiles.at(client, f"creative/{a.idea}/box-{x['n']}-{a.size}.png")
    tmp = out.with_suffix(".html")
    tmp.write_text(page)
    ads.screenshot(tmp, out, round(w * sc), 900)
    tmp.unlink()
    cpath = wsfiles.at(client, f"creative/{a.idea}/concept.json")
    person = cpath.exists() and ads.person_box_needed(json.loads(cpath.read_text()))
    if person:
        print(f"saved {len(boxes)} person box(es) for the {a.size} picture of {a.idea} attempt {x['n']}{' (guessed)' if getattr(a, 'auto', False) else ''}. "
              f"Open {wsfiles.rel(client, out)}: the pink frames must cover the head, face, hands and body. The words go in the empty space beside them, "
              "and a render fails if any word touches a frame. To let words sit on a plain shirt, mark only the face and hands yourself with --box.")
    else:
        print(f"saved the {a.size} product box for {a.idea} attempt {x['n']}. Open {wsfiles.rel(client, out)}: the pink frame must hug the WHOLE product.")
    return 0


def gate_ai(client: Path, c: dict, owner: str = ""):
    """An AI picture is used only after the likeness check passed and a person confirmed it, and it is still the same file."""
    ads = A()
    iid = owner or c["id"]
    lk = load_likeness(client, iid)
    last = lk["attempts"][-1] if lk["attempts"] else None
    if not last or c.get("photo") not in (last.get("files") or {"x": last["file"]}).values():
        raise ads.Fail(f"{c['id']}: the AI picture has no likeness record. Run generate, check it against the real thing, then likeness.")
    if last["status"] != "confirmed" or not last.get("confirmed_by"):
        look = (f" To see it inside the finished ad before that yes: ads.py render --idea {c['id']} --preview"
                if last["status"] == "passed" else "")
        raise ads.Fail(f"{c['id']}: attempt {last['n']} is '{last['status']}'. It needs a passed likeness check and a person's yes "
                       f"(ads.py likeness --idea {iid} --attempt {last['n']} --confirm \"Name\").{look}")
    for rel in (last.get("files") or {"x": last["file"]}).values():
        if not wsfiles.at(client, rel).exists():
            raise ads.Fail(f"{c['id']}: {rel} is gone")
    return last
