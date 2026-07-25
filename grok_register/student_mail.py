"""教培机构学生风格邮箱 local-part 生成。

格式（小写、仅字母数字下划线）：
  {firstname}_{lastname}_{major}_g{yy}_{student_id}

示例：
  james_wilson_cs_g26_250011
  priya_sharma_ai_g25_250012
  omar_hassan_data_g26_250013

人名覆盖：英美 / 德法意西葡加 / 印度 / 中东 / 南美 / 非洲。
"""

from __future__ import annotations

import random
import re
import secrets
import threading
from typing import Any, Mapping, Optional

# first, last — 均为 ASCII 小写
_NAME_POOLS: dict[str, list[tuple[str, str]]] = {
    "us_uk": [
        ("james", "wilson"),
        ("emma", "johnson"),
        ("oliver", "brown"),
        ("sophia", "taylor"),
        ("liam", "anderson"),
        ("ava", "thomas"),
        ("noah", "jackson"),
        ("mia", "white"),
        ("ethan", "harris"),
        ("isabella", "martin"),
        ("lucas", "thompson"),
        ("charlotte", "garcia"),
        ("mason", "martinez"),
        ("amelia", "robinson"),
        ("logan", "clark"),
        ("harper", "lewis"),
        ("benjamin", "walker"),
        ("evelyn", "hall"),
        ("alexander", "allen"),
        ("abigail", "young"),
        ("william", "king"),
        ("emily", "wright"),
        ("henry", "scott"),
        ("elizabeth", "green"),
        ("daniel", "baker"),
        ("sofia", "adams"),
        ("michael", "nelson"),
        ("ella", "carter"),
        ("jack", "mitchell"),
        ("grace", "perez"),
    ],
    "de": [
        ("hans", "mueller"),
        ("anna", "schmidt"),
        ("lukas", "schneider"),
        ("lena", "fischer"),
        ("felix", "weber"),
        ("mia", "wagner"),
        ("paul", "becker"),
        ("laura", "schulz"),
        ("jonas", "hoffmann"),
        ("lea", "schaefer"),
        ("maximilian", "koch"),
        ("emilia", "bauer"),
        ("tim", "richter"),
        ("clara", "klein"),
        ("niklas", "wolf"),
    ],
    "fr": [
        ("pierre", "martin"),
        ("marie", "bernard"),
        ("lucas", "dubois"),
        ("camille", "thomas"),
        ("hugo", "robert"),
        ("lea", "richard"),
        ("louis", "petit"),
        ("chloe", "durand"),
        ("gabriel", "leroy"),
        ("manon", "moreau"),
        ("arthur", "simon"),
        ("jade", "laurent"),
        ("nathan", "lefebvre"),
        ("lina", "michel"),
        ("raphael", "garcia"),
    ],
    "it": [
        ("marco", "rossi"),
        ("sofia", "russo"),
        ("luca", "ferrari"),
        ("giulia", "esposito"),
        ("alessandro", "bianchi"),
        ("chiara", "romano"),
        ("matteo", "colombo"),
        ("francesca", "ricci"),
        ("lorenzo", "marino"),
        ("alice", "greco"),
        ("andrea", "bruno"),
        ("valentina", "gallo"),
        ("giovanni", "conti"),
        ("elena", "deluca"),
        ("francesco", "mancini"),
    ],
    "es": [
        ("carlos", "garcia"),
        ("lucia", "rodriguez"),
        ("diego", "martinez"),
        ("maria", "lopez"),
        ("javier", "hernandez"),
        ("sofia", "gonzalez"),
        ("pablo", "perez"),
        ("carmen", "sanchez"),
        ("alejandro", "ramirez"),
        ("laura", "torres"),
        ("daniel", "flores"),
        ("paula", "rivera"),
        ("miguel", "gomez"),
        ("elena", "diaz"),
        ("adrian", "morales"),
    ],
    "pt": [
        ("joao", "silva"),
        ("ines", "santos"),
        ("pedro", "ferreira"),
        ("maria", "pereira"),
        ("tiago", "oliveira"),
        ("beatriz", "costa"),
        ("miguel", "rodrigues"),
        ("ana", "martins"),
        ("rafael", "jesus"),
        ("carolina", "sousa"),
        ("bruno", "fernandes"),
        ("rita", "goncalves"),
        ("diogo", "gomes"),
        ("sara", "lopes"),
        ("andre", "marques"),
    ],
    "ca": [
        ("liam", "macdonald"),
        ("olivia", "tremblay"),
        ("noah", "gagnon"),
        ("emma", "roy"),
        ("william", "cote"),
        ("charlotte", "bouchard"),
        ("benjamin", "gauthier"),
        ("sophia", "morin"),
        ("lucas", "lavoie"),
        ("ava", "fortin"),
        ("ethan", "lefebvre"),
        ("mia", "bergeron"),
        ("jacob", "pelletier"),
        ("isabella", "bouchard"),
        ("mason", "girard"),
    ],
    "in": [
        ("priya", "sharma"),
        ("arjun", "patel"),
        ("ananya", "reddy"),
        ("rahul", "singh"),
        ("isha", "gupta"),
        ("vikram", "kumar"),
        ("neha", "mehta"),
        ("rohan", "joshi"),
        ("kavya", "nair"),
        ("aditya", "iyer"),
        ("sanya", "desai"),
        ("karan", "malhotra"),
        ("divya", "chopra"),
        ("amit", "verma"),
        ("riya", "banerjee"),
        ("siddharth", "rao"),
        ("pooja", "agarwal"),
        ("dev", "kapoor"),
        ("anika", "bhat"),
        ("manish", "shah"),
    ],
    "me": [
        ("omar", "hassan"),
        ("fatima", "alami"),
        ("yusuf", "ibrahim"),
        ("layla", "khalil"),
        ("ahmed", "mansour"),
        ("sara", "nasser"),
        ("karim", "farouk"),
        ("noor", "saleh"),
        ("hassan", "abdullah"),
        ("amina", "rahman"),
        ("tariq", "haddad"),
        ("leila", "osman"),
        ("zain", "karim"),
        ("maya", "said"),
        ("samir", "qureshi"),
        ("rana", "hassan"),
        ("bilal", "ahmed"),
        ("dina", "mahmoud"),
        ("faisal", "ali"),
        ("hala", "youssef"),
    ],
    "sa": [
        ("diego", "silva"),
        ("camila", "santos"),
        ("mateus", "oliveira"),
        ("valentina", "souza"),
        ("lucas", "ferreira"),
        ("isabella", "almeida"),
        ("gabriel", "lima"),
        ("mariana", "costa"),
        ("rafael", "rodrigues"),
        ("sofia", "martinez"),
        ("thiago", "goncalves"),
        ("beatriz", "pereira"),
        ("andres", "ramirez"),
        ("catalina", "torres"),
        ("felipe", "castro"),
        ("juliana", "mendes"),
        ("bruno", "carvalho"),
        ("larissa", "ribeiro"),
        ("nicolas", "herrera"),
        ("antonella", "ruiz"),
    ],
    "af": [
        ("kwame", "mensah"),
        ("amara", "okonkwo"),
        ("chidi", "adebayo"),
        ("amina", "diallo"),
        ("thabo", "nkosi"),
        ("zuri", "mwangi"),
        ("kofi", "asante"),
        ("fatou", "sow"),
        ("jabari", "okafor"),
        ("nia", "kamau"),
        ("seko", "bandele"),
        ("aya", "traore"),
        ("tunde", "balogun"),
        ("zahra", "hassan"),
        ("ibrahim", "keita"),
        ("asha", "ndlovu"),
        ("musa", "suleiman"),
        ("//", "//"),  # placeholder removed below
        ("ademola", "oyewole"),
        ("safiya", "abubakar"),
        ("kelvin", "otieno"),
        ("chinwe", "eze"),
    ],
}

# clean invalid placeholder
_NAME_POOLS["af"] = [p for p in _NAME_POOLS["af"] if p[0] not in ("//", "") and p[1] not in ("//", "")]

_MAJORS = (
    "ai",
    "cs",
    "se",
    "python",
    "java",
    "web",
    "data",
    "ml",
    "cloud",
    "cyber",
    "cpp",
    "ui",
    "qa",
    "pm",
    "biz",
    "math",
    "eng",
    "bio",
    "fin",
    "media",
)

# 年级后缀：g24=2024 级 … g27=2027 级
_GRADES = ("g24", "g25", "g26", "g27")

_REGION_WEIGHTS = (
    ("us_uk", 18),
    ("in", 14),
    ("me", 12),
    ("sa", 12),
    ("af", 12),
    ("de", 8),
    ("fr", 8),
    ("es", 6),
    ("it", 5),
    ("pt", 3),
    ("ca", 2),
)

_lock = threading.Lock()
_student_id_seq = 0
_used_local_parts: set[str] = set()


def _slug(value: str) -> str:
    """姓名段禁止下划线，避免破坏 first_last_major_gYY_id 结构。"""
    text = str(value or "").strip().lower()
    text = re.sub(r"[^a-z0-9]+", "", text)
    return text


def _pick_region(rng: random.Random) -> str:
    regions = [r for r, _ in _REGION_WEIGHTS]
    weights = [w for _, w in _REGION_WEIGHTS]
    return rng.choices(regions, weights=weights, k=1)[0]


def _pick_name(rng: random.Random, region: Optional[str] = None) -> tuple[str, str, str]:
    region = region or _pick_region(rng)
    pool = _NAME_POOLS.get(region) or _NAME_POOLS["us_uk"]
    first, last = rng.choice(pool)
    return _slug(first), _slug(last), region


def _next_student_id(cfg: Mapping[str, Any] | None = None) -> str:
    """生成学号：默认 25xxxx 六位，进程内递增并带随机扰动。"""
    global _student_id_seq
    cfg = cfg or {}
    start = int(cfg.get("email_student_id_start") or 250011)
    start = max(100000, min(start, 989999))
    with _lock:
        if _student_id_seq <= 0:
            # 首次：从 start 附近随机起点，避免每次都从同一号开跑
            _student_id_seq = start + secrets.randbelow(40)
        else:
            _student_id_seq += 1 + secrets.randbelow(3)
        sid = _student_id_seq
    # 越界后回绕到 25 段
    if sid > 999999:
        sid = 250000 + (sid % 50000)
    return f"{sid:06d}"


def generate_student_local_part(
    cfg: Mapping[str, Any] | None = None,
    *,
    rng: Optional[random.Random] = None,
) -> str:
    """生成学生风格邮箱 local-part。

    配置（均可选）：
      - email_local_part_style: student | random（调用方决定）
      - email_student_id_start: 学号起点，默认 250011
      - email_student_majors: 逗号分隔专业列表
      - email_student_grades: 逗号分隔年级，如 g24,g25,g26
    """
    cfg = dict(cfg or {})
    rng = rng or random.Random(secrets.randbits(64))

    majors_raw = str(cfg.get("email_student_majors") or "").strip()
    majors = [_slug(x) for x in majors_raw.split(",") if _slug(x)] or list(_MAJORS)
    grades_raw = str(cfg.get("email_student_grades") or "").strip()
    grades = [_slug(x) for x in grades_raw.split(",") if _slug(x)] or list(_GRADES)
    # 规范化 g26 形式
    grades = [g if g.startswith("g") else f"g{g}" for g in grades]

    for _ in range(40):
        first, last, _region = _pick_name(rng)
        major = _slug(rng.choice(majors)) or "cs"
        grade = rng.choice(grades)
        grade = grade if str(grade).startswith("g") else f"g{_slug(grade)}"
        grade = re.sub(r"[^a-z0-9]", "", grade.lower())
        sid = _next_student_id(cfg)
        local = f"{first}_{last}_{major}_{grade}_{sid}"
        # 邮箱 local 长度保守限制（保留下划线结构）
        if len(local) > 48:
            local = f"{first[:8]}_{last[:8]}_{major}_{grade}_{sid}"[:48]
        with _lock:
            if local not in _used_local_parts:
                _used_local_parts.add(local)
                return local
        # 碰撞则换学号再试
    # 兜底
    suffix = secrets.token_hex(3)
    first, last, _ = _pick_name(rng)
    return f"{first}_{last}_cs_g26_{suffix}"[:48]


def describe_student_local_part(local_part: str) -> str:
    """解析 local-part 为可读说明（调试用）。"""
    parts = str(local_part or "").strip().lower().split("_")
    if (
        len(parts) >= 5
        and re.fullmatch(r"g\d{2}", parts[-2] or "")
        and re.fullmatch(r"\d{4,8}", parts[-1] or "")
    ):
        first, last = parts[0], parts[1]
        major = parts[2]
        grade = parts[-2]
        sid = parts[-1]
        return f"{first.title()} {last.title()} | major={major} | grade={grade} | id={sid}"
    return local_part
