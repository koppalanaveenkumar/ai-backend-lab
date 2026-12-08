from judge import judge, judge_faithful

Q = "What is his education?"
REF = "Associate of Arts in Accounting & Finance from Rayalaseema University (2018)."

tests = [
    (
        "correct, other words",  # name
        "He studied Accounting and Finance at Rayalaseema University, Finishing in 2018.",  # answer
        True,  # should_pass
    ),
    (
        "correct, other words",
        "He holds an Associate of Arts in Accounting and Finance from Rayalaseema University, completed in 2018.",
        True,
    ),
    ("wrong university", "He has an Associate of Arts from Osmania University.", False),
    ("refusal", "I couldn't find that in the documents.", False),
    (
        "extra made-up fact",
        "Associate of Arts in Accounting & Finance from Rayalaseema University (2018), plus a master's from IIT.",
        True,
    ),
]

correct = 0
for name, answer, should_pass in tests:
    passed, reason = judge(Q, answer, REF)
    right = passed == should_pass
    correct += right
    print(
        f"{'✅' if right else '❌ JUDGE WRONG':14} {name:22} judge={'PASS' if passed else 'FAIL'} | {reason}"
    )

print(f"\nJudge accuracy: {correct}/{len(tests)}")

print("\n--- Faithfulness judge ---")
DOCS = "EDUCATION Rayalaseema University | Associate of Arts - Accounting & Finance 03/2018"

faith_tests = [
    (
        "supported",
        "Associate of Arts in Accounting & Finance from Rayalaseema University, 2018.",
        True,
    ),
    (
        "invented master's",
        "Associate of Arts from Rayalaseema University, plus a master's from IIT.",
        False,
    ),
    (
        "wrong year",
        "Associate of Arts from Rayalaseema University, completed in 2015.",
        False,
    ),
]

for name, answer, should_pass in faith_tests:
    passed, reason = judge_faithful(answer, DOCS)
    right = passed == should_pass
    correct += right
    print(
        f"{'✅' if right else '❌ JUDGE WRONG':14} {name:22} judge={'PASS' if passed else 'FAIL'} | {reason}"
    )

print(f"\nJudge accuracy (both): {correct}/{len(tests) + len(faith_tests)}")
