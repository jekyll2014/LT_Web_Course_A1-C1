import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from check_grammar import sentences  # noqa: E402

SOURCE = """# {A1||A1}

## {Диалог||Dialogue}
– Ar **geri** kavą? Taip, geriu.
| Ji yra mokytoja. | {Она учительница.||She is a teacher.} |
Jis eina… Это мой дом.
EX 1 4 {Найдите и исправьте ошибку.||Find and correct the mistake.}
1. Mes yra namie šiandien.
EX 2 3 {Составьте фразу.||Make a phrase.}
1. Jis yra namie šiandien.

## {Ответы||Answers}
| 1 | Jis yra čia dabar. |
"""


def test_whole_sentences_without_wrong_ones_and_answers():
    assert sentences(SOURCE) == ['Ar geri kavą?', 'Ji yra mokytoja.', 'Jis yra namie šiandien.']
