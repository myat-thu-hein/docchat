"""Generate the two sample PDFs used by demo mode (original content, free to use).

Only needed if you want to change them:  uv run python -m scripts.make_sample_pdfs
Output: seed_data/northwind-employee-handbook.pdf, seed_data/honeybee-field-guide.pdf
"""

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

OUT = Path(__file__).resolve().parent.parent / "seed_data"

HANDBOOK = [
    (
        "Northwind Robotics Employee Handbook",
        [
            "Remote Work, Time Off and Benefits. Version 3.2, effective 1 March 2026. This handbook "
            "applies to all full-time and part-time employees of Northwind Robotics Ltd. Contractors "
            "should refer to their individual service agreements.",
            "Northwind Robotics designs autonomous warehouse robots. We have offices in Rotterdam and "
            "Austin, and about 40% of our 320 employees work remotely most of the week.",
        ],
    ),
    (
        "1. Remote and hybrid work",
        [
            "Every employee who has completed their 90-day probation period may work remotely up to "
            "four days per week, with manager approval. Roles in hardware assembly and the test lab "
            "are on-site roles and are not eligible for remote work.",
            "Core collaboration hours are 10:00 to 15:00 in the employee's home office time zone. "
            "Outside those hours, employees may plan their day freely as long as deadlines are met.",
            "Fully remote arrangements (five days per week) require approval from both the manager and "
            "the VP of People, and are reviewed every 12 months.",
            "Employees working remotely from another country for more than 30 days in a calendar year "
            "must get written approval from the People team first, because of tax and insurance rules.",
        ],
    ),
    (
        "2. Home office equipment",
        [
            "New remote and hybrid employees receive a one-time home office stipend of EUR 750 (or USD "
            "800 for US-based staff) to buy a desk, chair, monitor or other equipment. Receipts must be "
            "submitted through the expenses tool within 60 days of the start date.",
            "In addition, every employee receives a monthly internet allowance of EUR 40 (USD 45), paid "
            "automatically with the salary. Company laptops are replaced every three years.",
            "Lost or stolen company equipment must be reported to IT Security within 24 hours.",
        ],
    ),
    (
        "3. Paid time off",
        [
            "Full-time employees receive 27 days of paid vacation per year, plus public holidays in "
            "their country of employment. Part-time employees receive vacation in proportion to their "
            "contracted hours. Up to 5 unused vacation days may be carried over to the next year; "
            "carried-over days expire on 31 March.",
            "Sick leave does not count against vacation. For absences longer than three consecutive "
            "working days, employees must provide a doctor's note.",
            "Parental leave: birthing parents receive 16 weeks of fully paid leave, and non-birthing "
            "parents receive 8 weeks of fully paid leave, to be taken within the first year after the "
            "birth or adoption.",
            "Every employee also receives two paid volunteer days per year to support a charity of "
            "their choice.",
        ],
    ),
    (
        "4. Learning and development",
        [
            "Each employee has an annual learning budget of EUR 1,200 (USD 1,300) for courses, "
            "conferences, books and certifications related to their role. Unused budget does not roll "
            "over. Requests above EUR 500 need manager approval in advance.",
            "Employees may also spend up to four working hours per month on self-directed learning.",
        ],
    ),
    (
        "5. Security and expenses",
        [
            "All company devices must use full-disk encryption and the company password manager. "
            "Two-factor authentication is mandatory for every company account. Public Wi-Fi may only be "
            "used together with the company VPN.",
            "Business travel must be booked through the travel portal. Economy class is the default for "
            "flights under six hours. Meal expenses during travel are reimbursed up to EUR 60 per day.",
            "Expense claims must be submitted within 30 days, and are reimbursed with the next monthly "
            "salary payment.",
            "Questions about this handbook can be sent to people@northwind-robotics.example.",
        ],
    ),
]

BEES = [
    (
        "Honeybees: A Short Field Guide",
        [
            "This guide introduces the western honeybee (Apis mellifera): how a colony is organised, "
            "how bees communicate, how they make honey, and why they matter for agriculture.",
        ],
    ),
    (
        "The colony",
        [
            "A healthy colony in summer contains a single queen, a few hundred drones and between "
            "20,000 and 60,000 worker bees. All workers are female.",
            "The queen is the only fertile female. At the peak of the season she can lay up to 1,500 "
            "eggs per day. A queen usually lives two to five years.",
            "Drones are male bees. Their only role is to mate with a queen from another colony. They "
            "do not sting, and they are expelled from the hive before winter.",
            "Worker bees change jobs as they age: cleaning cells, feeding larvae, building wax comb, "
            "guarding the entrance, and finally foraging for nectar and pollen. A worker lives about "
            "five to six weeks in summer, but winter bees can live four to six months.",
        ],
    ),
    (
        "Communication: the waggle dance",
        [
            "Foragers tell their sisters where food is by dancing on the comb. In the waggle dance, "
            "the angle of the waggle run relative to vertical shows the direction of the food relative "
            "to the sun, and the duration of the waggle run shows the distance.",
            "For food sources closer than about 50 metres, bees perform a simpler round dance, which "
            "signals that food is nearby without giving a direction.",
            "Bees also communicate with pheromones. The queen's pheromone keeps the colony together "
            "and suppresses the development of new queens.",
        ],
    ),
    (
        "Making honey",
        [
            "Honey is made from flower nectar. Foragers carry nectar in a special honey stomach, and "
            "enzymes start breaking its sugars down on the way back to the hive.",
            "In the hive, bees spread the nectar in wax cells and fan it with their wings until its "
            "water content drops to about 17 to 18 percent. They then seal the cell with a wax cap.",
            "To produce one kilogram of honey, bees fly roughly the equivalent of three to four times "
            "around the Earth and visit several million flowers.",
        ],
    ),
    (
        "Why bees matter",
        [
            "Honeybees pollinate many fruit, nut and vegetable crops, including almonds, apples, "
            "blueberries and oilseed rape. About one third of the food we eat depends on pollinators.",
            "Threats to honeybees include the Varroa mite, pesticides, poor nutrition from large "
            "single-crop landscapes, and diseases such as American foulbrood.",
            "You can help bees by planting a variety of flowers that bloom from spring to autumn, "
            "avoiding pesticides in your garden, and leaving a shallow water source with stones.",
        ],
    ),
]


def build(path: Path, sections: list[tuple[str, list[str]]]) -> None:
    styles = getSampleStyleSheet()
    story: list[object] = []
    for i, (heading, paragraphs) in enumerate(sections):
        if i:
            story.append(PageBreak())
        story.append(Paragraph(heading, styles["Title" if i == 0 else "Heading1"]))
        story.append(Spacer(1, 12))
        for text in paragraphs:
            story.append(Paragraph(text, styles["BodyText"]))
            story.append(Spacer(1, 8))
    SimpleDocTemplate(str(path), pagesize=A4, title=sections[0][0]).build(story)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    build(OUT / "northwind-employee-handbook.pdf", HANDBOOK)
    build(OUT / "honeybee-field-guide.pdf", BEES)
    print(f"Wrote sample PDFs to {OUT}")
