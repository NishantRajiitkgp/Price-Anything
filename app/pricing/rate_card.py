"""GTA (Greater Toronto Area, Canada) rate card — researched, 2026.

Hourly rates are in CAD and were calibrated from real 2026 GTA / Canadian market data
(see SOURCES below). This is a CONSUMER task-marketplace (Airtasker / TaskRabbit /
HomeStars / Jiffy style): everyday people hiring everyday taskers.

Skill levels map to who actually does the work in this market:
  - junior  = student / hobbyist / newer independent tasker (lower end of market)
  - mid     = experienced independent tasker / solo pro (the typical going rate)
  - senior  = established, insured pro or small company (upper end)

This file is the single source of truth for pricing, which keeps estimates grounded and
consistent instead of being hallucinated by the LLM. Edit the numbers as you gather your
own data.

SOURCES (GTA / Canada, 2026):
  Cleaning      : independent $25-45/hr, agency $45-75/hr, market avg ~$49/hr
  Handyman      : insured GTA pros $75-150/hr (most $80-120); gig/independent lower
  Moving        : 2 movers+truck $100-160/hr -> labour-only ~$35-65/hr PER PERSON
  Assembly      : TaskRabbit Toronto avg ~$28/hr (IKEA dresser ~$114 flat)
  Gardening     : independent $20-30/hr (avg $22); landscaping companies $75-95/hr
  Painting      : $35-85/hr per painter (most $40-65); bedroom $450-900 flat
  Pet care      : dog walk $27-40 (30-60 min); hourly companion ~$41/hr
  Web dev       : freelance Toronto jr $44-72, mid $72-121, sr $121-193/hr
  Design        : freelance, consumer logo/graphics lower than agency
  Writing       : content jr $25-42, mid $42-72, sr $72-120; copy a bit higher
  Marketing     : social media jr $28-45, mid $45-78, sr $78-125/hr
  Admin/VA      : Canada jr $18-30, mid $30-50, sr $50-80/hr
  Photo/Video   : student $40-110/hr; event $150-500/hr; portrait $350-950/session
  Tutoring      : Toronto $30-100/hr (math avg ~$56, English ~$35)
  Accounting    : Toronto bookkeeper jr $28-46, mid $46-79, sr $79-127; CPA/tax higher
  Legal         : Ontario paralegal service fees $150-350/hr; FLSP family $70-300/hr
  Consulting    : Canada jr $45-72, mid $72-125, sr $125-200; Toronto mgmt avg ~$90/hr
  IT support    : IT contractor jr $70-90, mid $100-130, sr $140-180; helpdesk lower
  Data/analytics: Toronto data analyst jr $42-68, mid $68-116, sr $116-182/hr
  Translation   : $40-80/hr (general $25-75, specialized $60-150); ~$0.10-0.30/word
  Architecture  : freelance CAD drafter $40-80/hr; interior design consult $125-275/hr
  HR/recruiting : HR consulting $150-400/hr (quality); jr-mid $45-125/hr
"""

from app.schemas import Category, Complexity, SkillLevel

# Hourly rate (CAD) per category and skill level.
RATE_CARD: dict[Category, dict[SkillLevel, float]] = {
    # --- Physical / local tasks ---
    Category.handyman: {SkillLevel.junior: 45, SkillLevel.mid: 70, SkillLevel.senior: 105},
    Category.cleaning: {SkillLevel.junior: 30, SkillLevel.mid: 45, SkillLevel.senior: 65},
    Category.moving_delivery: {SkillLevel.junior: 35, SkillLevel.mid: 48, SkillLevel.senior: 65},
    Category.furniture_assembly: {SkillLevel.junior: 28, SkillLevel.mid: 38, SkillLevel.senior: 52},
    Category.gardening: {SkillLevel.junior: 25, SkillLevel.mid: 40, SkillLevel.senior: 65},
    Category.painting: {SkillLevel.junior: 35, SkillLevel.mid: 50, SkillLevel.senior: 72},
    Category.pet_care: {SkillLevel.junior: 22, SkillLevel.mid: 30, SkillLevel.senior: 42},
    # --- Digital / skilled tasks (consumer gig rates, not agency) ---
    Category.web_development: {SkillLevel.junior: 30, SkillLevel.mid: 45, SkillLevel.senior: 75},
    Category.design: {SkillLevel.junior: 25, SkillLevel.mid: 38, SkillLevel.senior: 60},
    Category.writing: {SkillLevel.junior: 25, SkillLevel.mid: 40, SkillLevel.senior: 65},
    Category.marketing: {SkillLevel.junior: 28, SkillLevel.mid: 45, SkillLevel.senior: 75},
    Category.admin: {SkillLevel.junior: 18, SkillLevel.mid: 28, SkillLevel.senior: 45},
    Category.photography_video: {SkillLevel.junior: 40, SkillLevel.mid: 68, SkillLevel.senior: 115},
    Category.tutoring: {SkillLevel.junior: 28, SkillLevel.mid: 42, SkillLevel.senior: 65},
    Category.events: {SkillLevel.junior: 25, SkillLevel.mid: 40, SkillLevel.senior: 62},
    # --- White-collar / professional services ---
    Category.accounting: {SkillLevel.junior: 40, SkillLevel.mid: 70, SkillLevel.senior: 120},
    Category.legal: {SkillLevel.junior: 90, SkillLevel.mid: 175, SkillLevel.senior: 300},
    Category.consulting: {SkillLevel.junior: 65, SkillLevel.mid: 110, SkillLevel.senior: 190},
    Category.it_support: {SkillLevel.junior: 50, SkillLevel.mid: 90, SkillLevel.senior: 150},
    Category.data_analytics: {SkillLevel.junior: 50, SkillLevel.mid: 90, SkillLevel.senior: 150},
    Category.translation: {SkillLevel.junior: 35, SkillLevel.mid: 55, SkillLevel.senior: 90},
    Category.architecture_design: {SkillLevel.junior: 45, SkillLevel.mid: 85, SkillLevel.senior: 160},
    Category.hr_recruiting: {SkillLevel.junior: 55, SkillLevel.mid: 95, SkillLevel.senior: 160},
    Category.general: {SkillLevel.junior: 25, SkillLevel.mid: 40, SkillLevel.senior: 60},
}

# Multiplier applied on top of the hourly rate based on task complexity.
COMPLEXITY_MULTIPLIER: dict[Complexity, float] = {
    Complexity.simple: 0.85,
    Complexity.medium: 1.0,
    Complexity.complex: 1.25,
    Complexity.very_complex: 1.5,
}

# Canadian minimum wage floor (CAD/hr). Ontario's minimum wage is ~$17.60 in 2026; we use
# $20 as a realistic marketplace floor so "simple" tasks are never priced below it.
MIN_HOURLY_RATE: float = 20.0

# Minimum total job price (CAD) for ON-SITE work. Taskers have a small-job minimum /
# call-out fee because they have to travel to you.
MIN_JOB_PRICE: float = 35.0

# Minimum total job price (CAD) for REMOTE / online work (video call, phone, digital
# delivery). No travel, so the floor is just a token minimum for the tasker's time.
MIN_REMOTE_JOB_PRICE: float = 10.0


def get_hourly_rate(category: Category, skill_level: SkillLevel) -> float:
    return RATE_CARD[category][skill_level]


def get_complexity_multiplier(complexity: Complexity) -> float:
    return COMPLEXITY_MULTIPLIER[complexity]
