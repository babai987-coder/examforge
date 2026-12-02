"""Seed initial settings and a 20-question demo exam for a user."""

from __future__ import annotations

from datetime import timedelta
from models import Exam, Question, Setting, db, utcnow

DEFAULT_SETTINGS = {
    "theme": "system",
    "accent": "indigo",
    "marks_correct": "4",
    "marks_negative": "0",
    "marks_by_type": "{}",
    "default_submit_unlock_minutes": "10",
    "timer_sound": "true",
    "shuffle_questions": "false",
    "shuffle_options": "false",
    "partial_blanks": "false",
    "daily_goal_questions": "30",
    "pomodoro_work_min": "25",
    "pomodoro_break_min": "5",
}

DEMO_QUESTIONS = [
    {
        "number": 1,
        "subject": "Physics",
        "topic": "Kinematics",
        "text": "A particle starts from rest with uniform acceleration $a = 2\\text{ m/s}^2$. What is the distance covered in the first $5\\text{ s}$?",
        "options": {"A": "10 m", "B": "20 m", "C": "25 m", "D": "50 m"},
        "correct_option": "C",
        "explanation": "Using $s = ut + \\frac{1}{2}at^2$ with $u = 0$: $s = 0 + \\frac{1}{2}(2)(5^2) = 25\\text{ m}$.",
    },
    {
        "number": 2,
        "subject": "Physics",
        "topic": "Optics",
        "text": "A concave mirror has a focal length of $15\\text{ cm}$. Where should an object be placed to obtain a real image of magnification $-1$?",
        "options": {"A": "15 cm", "B": "30 cm", "C": "45 cm", "D": "60 cm"},
        "correct_option": "B",
        "explanation": "A real image of unit magnification ($m = -1$) is formed when the object is at the centre of curvature $R = 2f = 30\\text{ cm}$.",
    },
    {
        "number": 3,
        "subject": "Physics",
        "topic": "Electrostatics",
        "text": "Two point charges $+2\\,\\mu\\text{C}$ and $+8\\,\\mu\\text{C}$ are separated by $30\\text{ cm}$. At what distance from $+2\\,\\mu\\text{C}$ is the net electric field zero?",
        "options": {"A": "10 cm", "B": "15 cm", "C": "20 cm", "D": "5 cm"},
        "correct_option": "A",
        "explanation": "Setting $\\frac{2}{x^2} = \\frac{8}{(30 - x)^2}$ gives $\\frac{30-x}{x} = 2 \\implies x = 10\\text{ cm}$.",
    },
    {
        "number": 4,
        "subject": "Physics",
        "topic": "Thermodynamics",
        "text": "An ideal monoatomic gas undergoes an isothermal expansion at $300\\text{ K}$. What is the change in its internal energy $\\Delta U$?",
        "options": {"A": "Positive", "B": "Negative", "C": "Zero", "D": "Depends on volume"},
        "correct_option": "C",
        "explanation": "For an ideal gas, internal energy $U$ depends only on temperature $T$. Since $\\Delta T = 0$, $\\Delta U = 0$.",
    },
    {
        "number": 5,
        "subject": "Physics",
        "topic": "Modern Physics",
        "text": "The work function of a metal is $2.2\\text{ eV}$. If light of photon energy $3.5\\text{ eV}$ is incident on it, what is the maximum kinetic energy of emitted photoelectrons?",
        "options": {"A": "1.3 eV", "B": "2.2 eV", "C": "5.7 eV", "D": "0.8 eV"},
        "correct_option": "A",
        "explanation": "By Einstein's photoelectric equation, $K_{\\max} = h\\nu - \\phi_0 = 3.5 - 2.2 = 1.3\\text{ eV}$.",
    },
    {
        "number": 6,
        "subject": "Chemistry",
        "topic": "Atomic Structure",
        "text": "Which set of quantum numbers $(n, l, m_l, m_s)$ is NOT permissible for an electron in an atom?",
        "options": {"A": "$(3, 2, -2, +1/2)$", "B": "$(4, 0, 0, -1/2)$", "C": "$(3, 3, -1, +1/2)$", "D": "$(2, 1, 0, -1/2)$"},
        "correct_option": "C",
        "explanation": "The azimuthal quantum number $l$ must satisfy $0 \\le l \\le n - 1$. For $n=3$, $l=3$ is invalid.",
    },
    {
        "number": 7,
        "subject": "Chemistry",
        "topic": "Chemical Bonding",
        "text": "What is the hybridisation and shape of $\\text{SF}_4$ according to VSEPR theory?",
        "options": {"A": "$sp^3$, Tetrahedral", "B": "$sp^3d$, See-saw", "C": "$sp^3d^2$, Square planar", "D": "$sp^2$, Trigonal planar"},
        "correct_option": "B",
        "explanation": "Sulfur in $\\text{SF}_4$ has 4 bond pairs and 1 lone pair, giving $sp^3d$ hybridisation and a see-saw geometry.",
    },
    {
        "number": 8,
        "subject": "Chemistry",
        "topic": "Equilibrium",
        "text": "What is the pH of a $10^{-3}\\text{ M}$ aqueous solution of $\\text{HCl}$ at $298\\text{ K}$?",
        "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
        "correct_option": "C",
        "explanation": "$\\text{HCl}$ is a strong acid, so $[\\text{H}^+] = 10^{-3}\\text{ M}$ and $\\text{pH} = 3$.",
    },
    {
        "number": 9,
        "subject": "Chemistry",
        "topic": "Organic Chemistry",
        "text": "Which of the following carbocations is the most stable?",
        "options": {"A": "$\\text{CH}_3^+$", "B": "$\\text{CH}_3\\text{CH}_2^+$", "C": "$(\\text{CH}_3)_2\\text{CH}^+$", "D": "$(\\text{CH}_3)_3\\text{C}^+$"},
        "correct_option": "D",
        "explanation": "Tertiary carbocation $(\\text{CH}_3)_3\\text{C}^+$ is stabilized by 9 $\\alpha$-hydrogens via hyperconjugation.",
    },
    {
        "number": 10,
        "subject": "Chemistry",
        "topic": "Electrochemistry",
        "text": "In the Daniell cell, which species undergoes oxidation at the anode?",
        "options": {"A": "$\\text{Cu}(s)$", "B": "$\\text{Zn}(s)$", "C": "$\\text{Cu}^{2+}(aq)$", "D": "$\\text{Zn}^{2+}(aq)$"},
        "correct_option": "B",
        "explanation": "Zinc has a lower reduction potential than copper, so $\\text{Zn}(s) \\to \\text{Zn}^{2+}(aq) + 2e^-$ occurs at the anode.",
    },
    {
        "number": 11,
        "subject": "Mathematics",
        "topic": "Calculus",
        "text": "Evaluate the definite integral $\\int_0^1 (3x^2 + 2x)\\,dx$.",
        "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
        "correct_option": "B",
        "explanation": "The antiderivative is $x^3 + x^2$. Evaluating from $0$ to $1$ gives $2$.",
    },
    {
        "number": 12,
        "subject": "Mathematics",
        "topic": "Algebra",
        "text": "If the roots of $x^2 - 5x + k = 0$ differ by $1$, what is the value of $k$?",
        "options": {"A": "4", "B": "6", "C": "8", "D": "12"},
        "correct_option": "B",
        "explanation": "$(\\alpha - \\beta)^2 = (\\alpha + \\beta)^2 - 4\\alpha\\beta \\implies 1 = 25 - 4k \\implies k = 6$.",
    },
    {
        "number": 13,
        "subject": "Mathematics",
        "topic": "Matrices",
        "text": "If $A = \\begin{pmatrix} 2 & 3 \\\\ 1 & 4 \\end{pmatrix}$, what is $\\det(A)$?",
        "options": {"A": "5", "B": "8", "C": "11", "D": "-5"},
        "correct_option": "A",
        "explanation": "$\\det(A) = (2)(4) - (3)(1) = 5$.",
    },
    {
        "number": 14,
        "subject": "Mathematics",
        "topic": "Probability",
        "text": "Two fair dice are rolled simultaneously. What is the probability of getting a sum equal to $7$?",
        "options": {"A": "$1/12$", "B": "$1/6$", "C": "$1/9$", "D": "$5/36$"},
        "correct_option": "B",
        "explanation": "6 favorable outcomes out of 36 total outcomes: $6/36 = 1/6$.",
    },
    {
        "number": 15,
        "subject": "Mathematics",
        "topic": "Trigonometry",
        "text": "What is the principal value of $\\sin^{-1}\\left(\\frac{\\sqrt{3}}{2}\\right)$?",
        "options": {"A": "$\\pi/6$", "B": "$\\pi/4$", "C": "$\\pi/3$", "D": "$\\pi/2$"},
        "correct_option": "C",
        "explanation": "Since $\\sin(\\pi/3) = \\sqrt{3}/2$, the principal value is $\\pi/3$.",
    },
    {
        "number": 16,
        "subject": "Biology",
        "topic": "Cell Biology",
        "text": "Which organelle is responsible for ATP synthesis through oxidative phosphorylation in eukaryotic cells?",
        "options": {"A": "Golgi apparatus", "B": "Lysosome", "C": "Mitochondrion", "D": "Peroxisome"},
        "correct_option": "C",
        "explanation": "The inner mitochondrial membrane houses the electron transport chain and ATP synthase.",
    },
    {
        "number": 17,
        "subject": "Biology",
        "topic": "Genetics",
        "text": "In a classic Mendelian monohybrid cross between two heterozygotes ($Tt \\times Tt$), what is the phenotypic ratio in the $F_2$ generation?",
        "options": {"A": "1 : 1", "B": "2 : 1", "C": "3 : 1", "D": "9 : 3 : 3 : 1"},
        "correct_option": "C",
        "explanation": "The $F_2$ genotypes yield a $3:1$ dominant-to-recessive phenotypic ratio.",
    },
    {
        "number": 18,
        "subject": "Biology",
        "topic": "Plant Physiology",
        "text": "Where do the light-dependent reactions of photosynthesis take place inside a chloroplast?",
        "options": {"A": "Stroma", "B": "Thylakoid membrane", "C": "Outer envelope", "D": "Matrix"},
        "correct_option": "B",
        "explanation": "Photosystems I and II are embedded in the thylakoid membranes.",
    },
    {
        "number": 19,
        "subject": "Biology",
        "topic": "Human Physiology",
        "text": "Which valve prevents backflow of blood from the left ventricle into the left atrium?",
        "options": {"A": "Tricuspid valve", "B": "Pulmonary valve", "C": "Bicuspid (Mitral) valve", "D": "Aortic valve"},
        "correct_option": "C",
        "explanation": "The bicuspid (mitral) valve guards the left atrioventricular opening.",
    },
    {
        "number": 20,
        "subject": "Biology",
        "topic": "Ecology",
        "text": "In a terrestrial food chain, approximately what percentage of energy is transferred from one trophic level to the next?",
        "options": {"A": "1%", "B": "10%", "C": "25%", "D": "50%"},
        "correct_option": "B",
        "explanation": "According to Lindeman's 10% law, about 10% of energy is transferred to the next level.",
    },
]


def seed_demo_for_user(user_id: int) -> None:
    """Seed default settings and a 20-question demo exam (no fake attempts or errors)."""
    Setting.set_many(user_id, DEFAULT_SETTINGS)

    if Exam.query.filter_by(user_id=user_id, is_demo=True).count() > 0:
        return

    exam = Exam(
        user_id=user_id,
        title="STEM Foundation Mock Test #1 (Demo)",
        type="1h",
        duration_min=60,
        marks_correct=4.0,
        marks_negative=1.0,
        shuffle_questions=False,
        shuffle_options=False,
        source="pdf",
        pdf_filename="demo_stem_mock_1.pdf",
        is_demo=True,
        created_at=utcnow() - timedelta(days=2),
    )
    db.session.add(exam)
    db.session.flush()

    for item in DEMO_QUESTIONS:
        q = Question(
            exam_id=exam.id,
            number=item["number"],
            text=item["text"],
            subject=item["subject"],
            topic=item["topic"],
            correct_option=item["correct_option"],
            explanation=item["explanation"],
            confidence=1.0,
        )
        q.options = item["options"]
        db.session.add(q)

    db.session.commit()
