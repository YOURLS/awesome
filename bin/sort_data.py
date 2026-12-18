#!/usr/bin/env python3
"""Sort the data files under data/, in place, as the README and the site will display them.

Categories are sorted by label, the catch-all one (Misc) last.
Entries are sorted by their label field (name, title, url...)
Files whose Section is not `ordered` are left untouched.

The files are reordered as text, block by block, so comments and layout survive. The result is parsed back
and compared to the original: the script refuses to write a file whose content would change beyond its order.

Usage:
  bin/sort_data.py           sort the files in place
  bin/sort_data.py --check   exit 1 if any file is not sorted, write nothing
"""

import argparse
import json
import os
import sys

import yaml

import awesome_data as data


class SortError(Exception):
    """A list could not be sorted safely. Carries a message meant for a human."""


def indentation(line):
    """Count the leading spaces of a line

    :param line: One line of text
    :return: Number of leading spaces
    """
    return len(line) - len(line.lstrip(' '))


def is_blank(line):
    """Tell whether a line holds nothing but whitespace

    :param line: One line of text
    :return: True for a blank line
    """
    return not line.strip()


def sort_list(lines, key, sort_by, indent=0, child=None):
    """Sort the block list found under `key:`, moving whole items around as text

    Each item keeps its own lines untouched. Items are separated by as many blank lines as the first two were.

    :param lines: Lines of a document, or of one item of a parent list
    :param key: Mapping key holding the list, eg 'plugins'
    :param sort_by: Function turning a parsed item into a sort key
    :param indent: Indentation of the `key:` line
    :param child: Optional (key, sort_by) to also sort a list nested in every item, eg integration entries
    :return: A new list of lines
    """
    try:
        start = lines.index(' ' * indent + key + ':') + 1
    except ValueError:
        raise SortError(f'no "{key}:" line at indentation {indent}') from None

    # The list runs until the next line that is not deeper than its key.
    end = start
    while end < len(lines) and (is_blank(lines[end]) or indentation(lines[end]) > indent):
        end += 1
    while end > start and is_blank(lines[end - 1]):
        end -= 1

    body = lines[start:end]
    first = next((i for i, line in enumerate(body) if not is_blank(line)), None)
    if first is None:
        return lines
    item_indent = indentation(body[first])
    marker = ' ' * item_indent + '- '
    starts = [i for i, line in enumerate(body) if line.startswith(marker)]
    if not starts or starts[0] != first:
        raise SortError(f'"{key}:" is not followed by a block list')

    items = []
    for begin, stop in zip(starts, starts[1:] + [len(body)]):
        block = body[begin:stop]
        while is_blank(block[-1]):
            block.pop()
        items.append(block)
    gap = starts[1] - starts[0] - len(items[0]) if len(items) > 1 else 0

    def parsed(block):
        """Parse one item on its own

        :param block: The lines of the item
        :return: The item as a dict
        """
        return yaml.safe_load('\n'.join(line[item_indent:] for line in block))[0]

    if child:
        items = [sort_list(block, child[0], child[1], item_indent + 2) for block in items]
    items.sort(key=lambda block: sort_by(parsed(block)))

    sorted_body = body[:first]
    for number, block in enumerate(items):
        if number:
            sorted_body.extend([''] * gap)
        sorted_body.extend(block)
    return lines[:start] + sorted_body + lines[end:]


def by_field(field):
    """Build a sort function on one field of an item

    :param field: The field to sort on, eg 'name'
    :return: Function turning a parsed item into a sort key
    """
    return lambda item: data.sort_key(str(item[field]))


def canonical(value):
    """Reduce a parsed document to a form that ignores the order of every list

    :param value: Any parsed YAML value
    :return: A JSON-compatible value where lists are sorted
    """
    if isinstance(value, dict):
        return {key: canonical(item) for key, item in value.items()}
    if isinstance(value, list):
        return sorted((canonical(item) for item in value), key=lambda item: json.dumps(item, sort_keys=True))
    return value


def sort_text(filename, text):
    """Sort the content of one data file

    :param filename: File name relative to data/, eg 'plugins.yml'
    :param text: The current content of the file
    :return: The sorted content, identical to text when the file keeps a manual order
    """
    section = data.SECTIONS[filename]
    if not section.ordered:
        return text

    lines = text.split('\n')
    if section.categories:
        lines = sort_list(lines, 'categories', data.category_key)
    child = (section.nested, by_field(section.child_label)) if section.child_label else None
    lines = sort_list(lines, section.key, by_field(section.label), child=child)
    result = '\n'.join(lines)

    if canonical(yaml.safe_load(result)) != canonical(yaml.safe_load(text)):
        raise SortError('sorting would change the content, not only its order')
    return result


def parse_args(argv):
    """Parse the command line

    :param argv: Arguments, without the program name
    :return: The parsed namespace
    """
    parser = argparse.ArgumentParser(
        description='Sort data/*.yml in place, in display order.',
        allow_abbrev=False,
    )
    parser.add_argument(
        '--check', action='store_true',
        help='do not write anything, exit 1 if a file is not sorted',
    )
    return parser.parse_args(argv)


def main(argv=None):
    """Entry point

    :param argv: Command line arguments, defaults to sys.argv[1:]
    :return: Exit status
    """
    args = parse_args(sys.argv[1:] if argv is None else argv)

    unsorted = []
    for filename in data.SECTIONS:
        # Refuse to touch a file that does not even load.
        try:
            data.load_file(filename)
        except data.DataFileError as error:
            print(f'\n{error}', file=sys.stderr)
            return 1

        path = os.path.join(data.DATA_DIR, filename)
        with open(path, encoding='utf-8') as handle:
            text = handle.read()
        try:
            result = sort_text(filename, text)
        except SortError as error:
            print(f'{filename}: {error}', file=sys.stderr)
            return 1
        if result == text:
            continue

        unsorted.append(filename)
        if not args.check:
            with open(path, 'w', encoding='utf-8') as handle:
                handle.write(result)

    if args.check:
        if unsorted:
            print(f'Not sorted: {", ".join(unsorted)}. Run bin/sort_data.py to fix.', file=sys.stderr)
            return 1
        print('Every data file is sorted.')
        return 0

    print(f'Sorted: {", ".join(unsorted)}.' if unsorted else 'Every data file was already sorted.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
