"""Tests for sort_data: text-level sorting of the data files."""

import pytest

import awesome_data as data
import sort_data


PLUGINS = '''# Header comment, kept.

categories:
  - slug: misc
    label: Misc
    description: Whatever.
  - slug: links
    label: Links
    description: "Links: all of them."

plugins:

  - name: beta
    url: https://example.org/beta
    description: Second.
    category: links
    # comment inside an entry, kept with it
    tags: [b]

  - name: Alpha
    url: https://example.org/alpha
    description: First.
    category: links
    tags: [a]
'''

INTEGRATIONS = '''categories:
  - slug: clients
    label: Clients
    description: C.

integrations:

  - platform: Python
    category: clients
    entries:
      - name: zeta
        url: https://example.org/z
        description: Z.
      - name: Alpha
        url: https://example.org/a
        description: A.

  - platform: Bash
    category: clients
    entries:
      - name: shell
        url: https://example.org/s
        description: S.
'''


def test_sorts_categories_and_entries_keeping_comments_and_layout():
    assert sort_data.sort_text('plugins.yml', PLUGINS) == '''# Header comment, kept.

categories:
  - slug: links
    label: Links
    description: "Links: all of them."
  - slug: misc
    label: Misc
    description: Whatever.

plugins:

  - name: Alpha
    url: https://example.org/alpha
    description: First.
    category: links
    tags: [a]

  - name: beta
    url: https://example.org/beta
    description: Second.
    category: links
    # comment inside an entry, kept with it
    tags: [b]
'''


def test_sorting_is_idempotent():
    once = sort_data.sort_text('plugins.yml', PLUGINS)
    assert sort_data.sort_text('plugins.yml', once) == once


def test_sorts_nested_integration_entries():
    result = sort_data.sort_text('integrations.yml', INTEGRATIONS)
    assert result.index('platform: Bash') < result.index('platform: Python')
    assert result.index('name: Alpha') < result.index('name: zeta')
    assert result.endswith('description: Z.\n')


def test_manual_files_are_left_untouched():
    text = PLUGINS.replace('plugins:', 'official:')
    assert sort_data.sort_text('official.yml', text) == text


def test_refuses_a_list_it_cannot_split():
    with pytest.raises(sort_data.SortError):
        sort_data.sort_text('themes.yml', 'themes:\n  oops: true\n')


def test_main_check_then_sort(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(data, 'SECTIONS', {'plugins.yml': data.Section('plugins', 'plugin')})
    monkeypatch.setattr(data, 'DATA_DIR', str(tmp_path))
    path = tmp_path / 'plugins.yml'
    path.write_text(PLUGINS, encoding='utf-8')

    assert sort_data.main(['--check']) == 1
    assert path.read_text(encoding='utf-8') == PLUGINS
    assert sort_data.main([]) == 0
    assert sort_data.main(['--check']) == 0
    assert 'Every data file is sorted.' in capsys.readouterr().out
