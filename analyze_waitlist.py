#!/usr/bin/env python3
"""
Analisis data waitlist Trippi dari export CSV Formspree.

Cara pakai:
  python3 analyze_waitlist.py <file_export.csv> [--exclude-domain videodesign.com]
  (default: cari waitlist_export.csv di folder ini)

Output:
  - Laporan 3 metric Fase 0 + breakdown (ke terminal)
  - File <nama>_deduped.csv (sudah dedupe, siap dipakai)

Asumsi kolom CSV = field yang di-POST ke Formspree:
  email, q1, q2, q3, v, src, utm_source, utm_medium, utm_campaign, tester, ts
  (+ Formspree nambah _date, _id, dll — diabaikan kalau ada)
"""
import csv, sys, os, argparse
from datetime import datetime, timezone

EXPECTED = ["email","q1","q2","q3","v","src","utm_source","utm_medium","utm_campaign","tester","ts"]

def find_col(row, name):
    # case-insensitive match
    for k in row:
        if k and k.lower() == name.lower():
            return k
    return None

def load(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def dedupe(rows, exclude_domains):
    best = {}
    order = 0
    for r in rows:
        email_raw = (r.get(find_col(r,"email")) or "").strip().lower()
        domain = email_raw.split("@")[-1] if "@" in email_raw else ""
        if any(d.lower() == domain.lower() for d in exclude_domains):
            continue  # buang test-entry
        key = email_raw if email_raw else f"_noemail_{order}"
        order += 1
        cur = best.get(key)
        if cur is None:
            best[key] = r
        else:
            # prioritas: row yang punya tester terisi
            cur_tester = (cur.get(find_col(cur,"tester")) or "").strip()
            r_tester = (r.get(find_col(r,"tester")) or "").strip()
            if not cur_tester and r_tester:
                best[key] = r
    return list(best.values())

def pct(n, d):
    return (100.0 * n / d) if d else 0.0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="?", default="waitlist_export.csv")
    ap.add_argument("--exclude-domain", action="append", default=[], help="domain test-entry yang dibuang (bisa diulang)")
    args = ap.parse_args()

    if not os.path.exists(args.csv):
        print(f"[X] File tidak ditemukan: {args.csv}")
        print("    Export CSV dari dashboard Formspree, lalu jalankan:")
        print(f"    python3 {os.path.basename(__file__)} namafile.csv")
        sys.exit(1)

    raw = load(args.csv)
    print(f"Baris mentah dari Formspree : {len(raw)}")

    deduped = dedupe(raw, args.exclude_domain)
    print(f"Setelah dedupe + buang test : {len(deduped)} partisipan unik")
    print("-" * 50)

    def col(r, name): return (r.get(find_col(r, name)) or "").strip()

    total = len(deduped)
    # metric 2: email -> survey selesai (q1,q2,q3 terisi)
    complete = [r for r in deduped if col(r,"q1") and col(r,"q2") and col(r,"q3")]
    # metric 3: % q2 = "Saya"
    q2_saya = [r for r in deduped if col(r,"q2").lower() == "saya"]
    # variant breakdown
    va = [r for r in deduped if col(r,"v").lower() == "a"]
    vb = [r for r in deduped if col(r,"v").lower() == "b"]
    # tester
    tester_yes = [r for r in deduped if col(r,"tester")]
    # src breakdown
    src_counts = {}
    for r in deduped:
        s = col(r,"src") or col(r,"utm_source") or "(tanpa src)"
        src_counts[s] = src_counts.get(s, 0) + 1

    print(f"METRIC 2  Email->survey selesai : {len(complete)}/{total}  ({pct(len(complete),total):.0f}%)")
    print(f"METRIC 3  q2='Saya' (coordinator) : {len(q2_saya)}/{total}  ({pct(len(q2_saya),total):.0f}%)")
    print(f"  Variant A (netral)  : {len(va)}")
    print(f"  Variant B (pain)    : {len(vb)}")
    print(f"  Early tester daftar : {len(tester_yes)}  ({pct(len(tester_yes),total):.0f}%)")
    print("-" * 50)
    print("Breakdown per sumber (src/utm):")
    for s, c in sorted(src_counts.items(), key=lambda x:-x[1]):
        print(f"  {s:24s} {c}")
    print("-" * 50)
    print("METRIC 1  Visitor->email : BUTUH klik bit.ly sebagai denominator.")
    print("          Hitung manual = (klik bit.ly) / " + str(total) + " partisipan.")
    print("          Target Fase 0 = 5-10%.")

    # tulis CSV bersih
    base, ext = os.path.splitext(args.csv)
    out = base + "_deduped.csv"
    if deduped:
        # tulis pakai kolom EXPECTED (urutan rapi) + _date kalau ada
        cols = [c for c in EXPECTED]
        # tambah kolom formspree lain yg berguna
        extra = [k for k in deduped[0].keys() if k and k.lower().startswith("_") and k not in cols]
        cols = cols + extra
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for r in deduped:
                w.writerow({c: r.get(find_col(r,c), "") for c in cols})
        print(f"\nCSV bersih ditulis: {out}")

if __name__ == "__main__":
    main()
