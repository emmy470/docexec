from docexec.parser import parse_document, parse_text
from docexec.parser.rst import parse_rst


def test_rst_code_block_line_numbers_and_content() -> None:
    text = """\
Title

.. docexec: assert-exit 0
   stdout-contains "hi"

.. code-block:: bash
   :linenos:

   echo hi
"""

    blocks = parse_rst(text, file="guide.rst")

    assert len(blocks) == 1
    block = blocks[0]
    assert block.file == "guide.rst"
    assert block.line == 6
    assert block.code_start_line == 9
    assert block.lang == "bash"
    assert block.code == "echo hi\n"
    assert block.annotation == 'assert-exit 0\nstdout-contains "hi"'
    assert block.annotation_line == 3


def test_rst_code_alias_and_relative_indentation() -> None:
    text = """\
.. code:: python

   if True:
       print("ok")
"""

    blocks = parse_rst(text, file="guide.rst")

    assert blocks[0].lang == "python"
    assert blocks[0].code == 'if True:\n    print("ok")\n'


def test_rst_non_code_directive_is_ignored() -> None:
    text = """\
.. note::

   This is not executable.
"""

    assert parse_rst(text, file="guide.rst") == []


def test_rst_annotation_is_not_attached_across_normal_text() -> None:
    text = """\
.. docexec: assert-exit 0

Some prose.

.. code-block:: bash

   echo hi
"""

    blocks = parse_rst(text, file="guide.rst")

    assert blocks[0].annotation is None


def test_parse_document_dispatches_by_suffix(tmp_path) -> None:
    path = tmp_path / "guide.rst"
    path.write_text(
        """\
.. code-block:: bash

   echo hi
""",
        encoding="utf-8",
    )

    blocks = parse_document(path, root=tmp_path)

    assert blocks[0].file == "guide.rst"
    assert blocks[0].lang == "bash"


def test_parse_text_dispatches_rst_by_file_suffix() -> None:
    blocks = parse_text(
        """\
.. code-block:: bash

   echo hi
""",
        file="guide.rst",
    )

    assert blocks[0].code == "echo hi\n"
