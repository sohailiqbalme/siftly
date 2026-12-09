# m10_evaluation — shared fixtures for the NFR measurement harness.
#
# The `eval_env` fixture itself lives in evaluation_env.py; importing
# it here registers it with pytest for every test in this directory,
# so the test modules do not import the fixture name themselves (that
# would shadow the fixture parameter of the same name).

from tests.evaluation.evaluation_env import eval_env  # noqa: F401
