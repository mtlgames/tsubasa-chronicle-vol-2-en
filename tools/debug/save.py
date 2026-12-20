"""Save editor and checksum fixer for Tsubasa Chronicle Vol. 2 (NDS, DeSmuME .dsv).

Always edits from a real game-written base save (e.g. work/saves/base.dsv), never zeros.
See tools/debug/save_layout.md for the verified field map and checksum algorithm.

Usage:
    python -X utf8 tools/debug/save.py work/saves/base.dsv --verify
    python -X utf8 tools/debug/save.py work/saves/base.dsv -o work/saves/test_ch3_rich.dsv --world 2 --stage 2 --stress
"""
import argparse
import os
import struct
import sys

EEPROM_SIZE = 0x2000
SAVE_OFF = 0x10
PAYLOAD_LEN = 0x1E38
BLOCK_LEN = 0x1E58
MAGIC = b"SAMPLE00 aff0.80"


def calc_checksum(payload: bytes) -> tuple[int, int]:
    assert len(payload) == PAYLOAD_LEN
    s = sum(payload) & 0xFFFF
    return s, (-s) & 0xFFFF


def fix_checksum(buf: bytearray) -> tuple[int, int]:
    payload = bytes(buf[SAVE_OFF : SAVE_OFF + PAYLOAD_LEN])
    s, ns = calc_checksum(payload)
    footer = SAVE_OFF + PAYLOAD_LEN
    struct.pack_into("<H", buf, footer + 0x00, 1)
    buf[footer + 0x08 : footer + 0x18] = MAGIC
    struct.pack_into("<HH", buf, footer + 0x1C, s, ns)
    return s, ns


def verify_save(buf: bytes) -> tuple[bool, dict]:
    if len(buf) < EEPROM_SIZE:
        return False, {"error": f"file too short: {len(buf)} < {EEPROM_SIZE}"}
    payload = buf[SAVE_OFF : SAVE_OFF + PAYLOAD_LEN]
    footer = buf[SAVE_OFF + PAYLOAD_LEN : SAVE_OFF + BLOCK_LEN]
    hdr_magic = payload[0:4]
    valid_flag = struct.unpack_from("<H", footer, 0x00)[0]
    foot_magic = footer[0x08:0x18]
    stored_sum, stored_neg = struct.unpack_from("<HH", footer, 0x1C)
    comp_sum, comp_neg = calc_checksum(payload)

    world, stage = payload[0x31E], payload[0x31F]
    game_clear = payload[0x31D]
    money = struct.unpack_from("<I", payload, 0x7B0)[0]
    lv, hp, maxhp = struct.unpack_from("<hhh", payload, 0x78C)
    has_flag = any(b == 1 for b in payload[0x320:0x520])
    ok = (
        hdr_magic == b"1100"
        and valid_flag == 1
        and foot_magic == MAGIC
        and stored_sum == comp_sum
        and stored_neg == comp_neg
        and (comp_sum | comp_neg) != 0
    )
    info = {
        "ok": ok,
        "hdr_magic": hdr_magic,
        "foot_magic": foot_magic,
        "checksum": f"0x{stored_sum:04X}/0x{stored_neg:04X} (expected 0x{comp_sum:04X}/0x{comp_neg:04X})",
        "world": world,
        "stage": stage,
        "game_clear": game_clear,
        "money": money,
        "level": lv,
        "hp": f"{hp}/{maxhp}",
        "non_empty": has_flag,
    }
    return ok, info


def edit_save(buf: bytearray, args: argparse.Namespace) -> None:
    p = SAVE_OFF
    # Ensure non-empty save marker (0x02033CBC checks save[0x320..0x51F] for any byte == 1)
    if not any(buf[p + 0x320 + i] == 1 for i in range(0x200)):
        buf[p + 0x320] = 1
    if args.world is not None:
        buf[p + 0x31E] = args.world & 0xFF
    if args.stage is not None:
        buf[p + 0x31F] = args.stage & 0xFF
    if args.clear is not None:
        buf[p + 0x31D] = 1 if args.clear else 0
    if args.money is not None:
        struct.pack_into("<I", buf, p + 0x7B0, args.money)
    if args.level is not None or args.hp is not None or args.maxhp is not None:
        for off in (0x78C, 0x798, 0x7A4):
            lv, hp, mhp = struct.unpack_from("<hhh", buf, p + off)
            if args.level is not None:
                lv = args.level
            if args.maxhp is not None:
                mhp = args.maxhp
            if args.hp is not None:
                hp = args.hp
            elif args.maxhp is not None:
                hp = mhp
            struct.pack_into("<hhh", buf, p + off, lv, hp, mhp)
    if args.unlock_events:
        for i in range(0x200):
            buf[p + 0x320 + i] = 1
        for i in range(0x100):
            buf[p + 0x520 + i] = 1
    if args.unlock_gallery:
        for i in range(0xF2):
            buf[p + 0x7E8 + i] = 1
    if args.unlock_cafe:
        for i in range(0x6C):
            buf[p + 0x620 + i] = 1
    # Put longest item names first (14=Book of Rebirth: Scissors, 8=Treasure of Protection, 13=Rock, 15=Paper, 3=Crest of Protection)
    item_order = [14, 8, 13, 15, 3, 7, 0, 4, 2, 5, 6, 1, 9, 12, 21, 23, 22, 10, 24, 11, 18, 19, 20, 25, 16, 17]
    if args.fill_items:
        for idx, item_id in enumerate(item_order):
            struct.pack_into("<BB", buf, p + 0x7B4 + idx * 2, item_id, 99)
    if args.fill_cards:
        # Stock cards: 128 x 8 B at +0x95C (u8 id, s8 attr, s16 atk, s16 def, u16 exp)
        for i in range(128):
            struct.pack_into("<BbhhH", buf, p + 0x95C + i * 8, (i + 1) & 0xFF, (i % 5) + 1, 20 + i, 20 + i, 1)
    if args.stress:
        buf[p + 0x31D] = 1
        struct.pack_into("<I", buf, p + 0x7B0, 999999)
        for off in (0x78C, 0x798, 0x7A4):
            struct.pack_into("<hhh", buf, p + off, 99, 999, 999)
        for idx, item_id in enumerate(item_order):
            struct.pack_into("<BB", buf, p + 0x7B4 + idx * 2, item_id, 99)
        for i in range(0xF2):
            buf[p + 0x7E8 + i] = 1
        for i in range(0x6C):
            buf[p + 0x620 + i] = 1
        for i in range(128):
            struct.pack_into("<BbhhH", buf, p + 0x95C + i * 8, (i + 1) & 0xFF, (i % 5) + 1, 99, 99, 1)
    fix_checksum(buf)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help="game-written base .dsv save file")
    ap.add_argument("-o", "--output", help="output .dsv path")
    ap.add_argument("--verify", action="store_true", help="verify checksum and print fields")
    ap.add_argument("--world", type=int, help="0-indexed world (0..10)")
    ap.add_argument("--stage", type=int, help="0-indexed stage (0..4)")
    ap.add_argument("--clear", type=int, choices=[0, 1], help="game_clear flag")
    ap.add_argument("--money", type=int, help="coins (u32)")
    ap.add_argument("--level", type=int, help="party level (s16)")
    ap.add_argument("--hp", type=int, help="party current HP (s16)")
    ap.add_argument("--maxhp", type=int, help="party max HP (s16)")
    ap.add_argument("--unlock-events", action="store_true", help="set all story event flags")
    ap.add_argument("--unlock-gallery", action="store_true", help="unlock all Gallery entries")
    ap.add_argument("--unlock-cafe", action="store_true", help="unlock all Cafe recipes/dishes")
    ap.add_argument("--fill-items", action="store_true", help="set item/ingredient counts to 99")
    ap.add_argument("--fill-cards", action="store_true", help="populate all 128 stock card slots")
    ap.add_argument("--stress", action="store_true", help="max money/stats/items/gallery/cafe/cards preset")
    args = ap.parse_args(argv)

    with open(args.input, "rb") as f:
        data = bytearray(f.read())
    if args.verify and not args.output:
        ok, info = verify_save(data)
        for k, v in info.items():
            print(f"  {k}: {v}")
        return 0 if ok else 1

    edit_save(data, args)
    out = args.output or args.input
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)
    ok, info = verify_save(data)
    print(f"wrote {out} ({len(data)} B): ok={ok} world={info['world']} stage={info['stage']} "
          f"lv={info['level']} hp={info['hp']} money={info['money']} csum={info['checksum']}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
