#!/usr/bin/env python3
"""
Cypher to SQL Translator

Translates Cypher MATCH queries to SQL for graph-in-relational-DB schema.
"""

import re
import sys
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class SqlConfig:
    """Configuration for SQL generation."""
    entity_table: str = "entities"
    link_table: str = "links"
    entity_id_col: str = "entity_id"
    src_entity_id_col: str = "src_entity_id"
    dst_entity_id_col: str = "dst_entity_id"
    entity_label_col: str = "label"
    link_label_col: str = "label"


def quote_value(value: Any) -> str:
    """Smart quoting: strings get quotes, numbers/booleans don't."""
    if isinstance(value, str):
        # Escape single quotes by doubling them
        escaped = value.replace("'", "''")
        return f"'{escaped}'"
    elif isinstance(value, bool):
        return str(value).upper()
    else:
        return str(value)


def parse_properties(prop_str: str) -> Dict[str, Any]:
    """Parse property map like {name: 'Alice', age: 30}."""
    if not prop_str or prop_str.strip() == "{}":
        return {}

    # Remove outer braces
    prop_str = prop_str.strip()[1:-1]

    properties = {}
    # Simple parser for key: value pairs
    # This is a basic implementation - may need enhancement for complex cases
    parts = prop_str.split(',')
    for part in parts:
        if ':' in part:
            key, value = part.split(':', 1)
            key = key.strip()
            value = value.strip()

            # Try to parse value type
            if value.startswith('"') or value.startswith("'"):
                # String value
                properties[key] = value[1:-1]
            elif value.lower() == 'true':
                properties[key] = True
            elif value.lower() == 'false':
                properties[key] = False
            else:
                # Try as number
                try:
                    if '.' in value:
                        properties[key] = float(value)
                    else:
                        properties[key] = int(value)
                except ValueError:
                    properties[key] = value

    return properties


def parse_node(node_str: str) -> Dict[str, Any]:
    """Parse node pattern like (a:Person {age: 30}) -> {alias, label, properties}."""
    node_str = node_str.strip()[1:-1]  # Remove outer parens

    alias = ""
    label = ""
    properties = {}

    # Check for properties first
    if '{' in node_str:
        before_props, prop_part = node_str.split('{', 1)
        properties = parse_properties('{' + prop_part)
    else:
        before_props = node_str

    # Parse alias and label from the part before properties
    if ':' in before_props:
        parts = before_props.split(':', 1)
        alias = parts[0].strip()
        label = parts[1].strip()
    else:
        alias = before_props.strip()

    return {
        "alias": alias,
        "label": label,
        "properties": properties
    }


def parse_edge(edge_str: str) -> Dict[str, Any]:
    """Parse edge pattern like -[r:KNOWS {since: 2020}]-> -> {alias, label, properties, direction}."""
    # Determine direction
    direction = None
    if edge_str.startswith('<'):
        direction = '<'
        edge_str = edge_str[1:]

    if edge_str.endswith('>'):
        if direction == '<':
            # Shouldn't happen in valid Cypher
            raise ValueError(f"Invalid edge pattern: {edge_str}")
        direction = '>'
        edge_str = edge_str[:-1]

    # Remove outer brackets and hyphens
    edge_str = edge_str.strip('-').strip()

    if not edge_str.startswith('[') or not edge_str.endswith(']'):
        raise ValueError(f"Invalid edge pattern: {edge_str}")

    edge_str = edge_str[1:-1]  # Remove brackets

    alias = ""
    label = ""
    properties = {}

    # Check for properties first
    if '{' in edge_str:
        before_props, prop_part = edge_str.split('{', 1)
        properties = parse_properties('{' + prop_part)
    else:
        before_props = edge_str

    # Parse alias and label from the part before properties
    if ':' in before_props:
        parts = before_props.split(':', 1)
        alias = parts[0].strip()
        label = parts[1].strip()
    else:
        alias = before_props.strip()

    return {
        "alias": alias,
        "label": label,
        "properties": properties,
        "direction": direction
    }


def parse_pattern(pattern_str: str, is_optional: bool = False) -> Dict[str, Any]:
    """Parse a single pattern like (a:Person)-[r:KNOWS]->(b:Person)."""
    pattern_str = pattern_str.strip()

    # Split pattern into nodes and edges
    # Use regex to find nodes and edges
    node_pattern = r'\([^)]+\)'
    edge_pattern = r'<?-\[[^\]]+\]->?'

    nodes = []
    edges = []

    # Find all nodes
    node_matches = list(re.finditer(node_pattern, pattern_str))
    for match in node_matches:
        nodes.append(parse_node(match.group()))

    # Find all edges
    edge_matches = list(re.finditer(edge_pattern, pattern_str))
    for match in edge_matches:
        edges.append(parse_edge(match.group()))

    return {
        "nodes": nodes,
        "edges": edges,
        "is_optional": is_optional
    }


def parse_match_clause(match_clause: str) -> List[Dict[str, Any]]:
    """Parse MATCH or OPTIONAL MATCH clause into list of patterns."""
    # Check if optional
    is_optional = match_clause.strip().upper().startswith('OPTIONAL')

    # Remove MATCH or OPTIONAL MATCH keyword
    match_clause = re.sub(r'^(OPTIONAL\s+)?MATCH\s+', '', match_clause.strip(), flags=re.IGNORECASE)

    # Split by commas (but not commas inside {} or [])
    patterns = []
    current_pattern = ""
    depth = 0

    for char in match_clause:
        if char in '{[(':
            depth += 1
        elif char in '}])':
            depth -= 1
        elif char == ',' and depth == 0:
            if current_pattern.strip():
                patterns.append(parse_pattern(current_pattern.strip(), is_optional))
            current_pattern = ""
            continue

        current_pattern += char

    # Add last pattern
    if current_pattern.strip():
        patterns.append(parse_pattern(current_pattern.strip(), is_optional))

    return patterns


def generate_property_checks(alias: str, properties: Dict[str, Any]) -> str:
    """Generate SQL property check conditions."""
    if not properties:
        return ""

    checks = []
    for key, value in properties.items():
        checks.append(f"{alias}.{key} = {quote_value(value)}")

    return " AND ".join(checks)


def generate_entity_join(alias: str, label: str, properties: Dict[str, Any],
                        is_left_join: bool, config: SqlConfig, is_first: bool = False) -> str:
    """Generate entity join SQL."""
    join_type = "LEFT JOIN" if is_left_join else "JOIN"
    if is_first:
        join_type = "FROM"

    conditions = []
    if label:
        conditions.append(f"{alias}.{config.entity_label_col}='{label}'")

    prop_checks = generate_property_checks(alias, properties)
    if prop_checks:
        conditions.append(prop_checks)

    if is_first:
        if conditions:
            return f"FROM {config.entity_table} {alias}"
        else:
            return f"FROM {config.entity_table} {alias}"
    else:
        if conditions:
            condition_str = " and ".join(conditions)
            return f"{join_type} {config.entity_table} {alias} ON ({condition_str})"
        else:
            return f"{join_type} {config.entity_table} {alias}"


def generate_link_join(edge_alias: str, from_node: str, to_node: str, direction: Optional[str],
                      label: str, properties: Dict[str, Any], is_left_join: bool,
                      config: SqlConfig) -> Tuple[str, str]:
    """Generate link join SQL. Returns (link_join, next_entity_join_condition)."""
    join_type = "LEFT JOIN" if is_left_join else "JOIN"

    link_conditions = []

    # Direction-based conditions
    if direction is None:
        # Undirected - bidirectional check
        link_conditions.append(
            f"({edge_alias}.{config.src_entity_id_col} = {from_node}.{config.entity_id_col} "
            f"or {edge_alias}.{config.dst_entity_id_col} = {from_node}.{config.entity_id_col})"
        )
    elif direction == '>':
        # Forward direction
        link_conditions.append(f"{edge_alias}.{config.src_entity_id_col} = {from_node}.{config.entity_id_col}")
    elif direction == '<':
        # Backward direction
        link_conditions.append(f"{edge_alias}.{config.dst_entity_id_col} = {from_node}.{config.entity_id_col}")

    # Label check
    if label:
        link_conditions.append(f"{edge_alias}.{config.link_label_col}='{label}'")

    # Property checks
    prop_checks = generate_property_checks(edge_alias, properties)
    if prop_checks:
        link_conditions.append(prop_checks)

    link_join = f"{join_type} {config.link_table} {edge_alias} ON ({' and '.join(link_conditions)})"

    # Generate condition for next entity join
    if direction is None:
        # Undirected - next entity can match either end
        entity_condition = (
            f"({to_node}.{config.entity_id_col} = {edge_alias}.{config.src_entity_id_col} "
            f"or {to_node}.{config.entity_id_col} = {edge_alias}.{config.dst_entity_id_col})"
        )
    elif direction == '>':
        entity_condition = f"{to_node}.{config.entity_id_col} = {edge_alias}.{config.dst_entity_id_col}"
    elif direction == '<':
        entity_condition = f"{to_node}.{config.entity_id_col} = {edge_alias}.{config.src_entity_id_col}"

    return link_join, entity_condition


def format_on_clause(conditions: List[str]) -> str:
    """Format ON clause conditions with proper indentation."""
    if not conditions:
        return "()"

    if len(conditions) == 1:
        return f"(\n  {conditions[0]}\n)"

    # Multiple conditions - join with AND on separate lines
    formatted = "(\n  " + " AND\n  ".join(conditions) + "\n)"
    return formatted


def generate_sql(patterns: List[Dict[str, Any]], config: SqlConfig = SqlConfig()) -> str:
    """Generate SQL FROM/JOIN clauses from parsed patterns."""
    sql_parts = []
    is_first_entity = True
    node_constraints_in_joins = set()  # Track which nodes have had their constraints included

    for pattern in patterns:
        nodes = pattern["nodes"]
        edges = pattern["edges"]
        is_optional = pattern["is_optional"]

        # Process pattern as sequence: node, edge, node, edge, node...
        for i, node in enumerate(nodes):
            node_alias = node["alias"]

            if is_first_entity:
                # First node overall - FROM with no conditions
                sql_parts.append(f"FROM {config.entity_table} {node_alias}")
                is_first_entity = False
                # Don't add to node_constraints_in_joins yet - constraints go in first link join

            if i > 0:
                # Subsequent nodes in this pattern - need edge connection
                edge = edges[i - 1]
                prev_node = nodes[i - 1]
                prev_alias = prev_node["alias"]

                # Build link join conditions
                join_type = "LEFT JOIN" if is_optional else "JOIN"
                link_conditions = []

                # Add link direction conditions FIRST
                if edge["direction"] is None:
                    # Undirected
                    link_conditions.append(
                        f"({edge['alias']}.{config.src_entity_id_col} = {prev_alias}.{config.entity_id_col} "
                        f"or {edge['alias']}.{config.dst_entity_id_col} = {prev_alias}.{config.entity_id_col})"
                    )
                elif edge["direction"] == '>':
                    link_conditions.append(f"{edge['alias']}.{config.src_entity_id_col} = {prev_alias}.{config.entity_id_col}")
                elif edge["direction"] == '<':
                    link_conditions.append(f"{edge['alias']}.{config.dst_entity_id_col} = {prev_alias}.{config.entity_id_col}")

                # Then add previous node's constraints if not yet included
                if prev_alias not in node_constraints_in_joins:
                    if prev_node["label"]:
                        link_conditions.append(f"{prev_alias}.{config.entity_label_col}='{prev_node['label']}'")
                    prev_props = generate_property_checks(prev_alias, prev_node["properties"])
                    if prev_props:
                        link_conditions.append(prev_props)
                    node_constraints_in_joins.add(prev_alias)

                # Add link label and properties
                if edge["label"]:
                    link_conditions.append(f"{edge['alias']}.{config.link_label_col}='{edge['label']}'")
                edge_props = generate_property_checks(edge["alias"], edge["properties"])
                if edge_props:
                    link_conditions.append(edge_props)

                sql_parts.append(f"{join_type} {config.link_table} {edge['alias']} ON {format_on_clause(link_conditions)}")

                # Build entity join for current node
                entity_conditions = []

                # Add connection to link FIRST
                if edge["direction"] is None:
                    entity_conditions.append(
                        f"({node_alias}.{config.entity_id_col} = {edge['alias']}.{config.src_entity_id_col} "
                        f"or {node_alias}.{config.entity_id_col} = {edge['alias']}.{config.dst_entity_id_col})"
                    )
                elif edge["direction"] == '>':
                    entity_conditions.append(f"{node_alias}.{config.entity_id_col} = {edge['alias']}.{config.dst_entity_id_col}")
                elif edge["direction"] == '<':
                    entity_conditions.append(f"{node_alias}.{config.entity_id_col} = {edge['alias']}.{config.src_entity_id_col}")

                # Then add node label and properties
                if node["label"]:
                    entity_conditions.append(f"{node_alias}.{config.entity_label_col}='{node['label']}'")
                node_props = generate_property_checks(node_alias, node["properties"])
                if node_props:
                    entity_conditions.append(node_props)

                sql_parts.append(f"{join_type} {config.entity_table} {node_alias} ON {format_on_clause(entity_conditions)}")
                node_constraints_in_joins.add(node_alias)

    return "\n".join(sql_parts)


def translate(cypher_query: str, config: SqlConfig = SqlConfig()) -> str:
    """Translate Cypher query to SQL."""
    # Extract all MATCH/OPTIONAL MATCH clauses and WHERE clause
    where_clause = ""
    match_part = cypher_query

    # Case-insensitive WHERE search
    where_match = re.search(r'\bWHERE\b', cypher_query, re.IGNORECASE)
    if where_match:
        match_part = cypher_query[:where_match.start()].strip()
        where_clause = cypher_query[where_match.start():].strip()

    # Find all MATCH and OPTIONAL MATCH clauses
    # Pattern to find MATCH or OPTIONAL MATCH keywords
    match_clauses = re.split(r'\b(OPTIONAL\s+MATCH|MATCH)\b', match_part, flags=re.IGNORECASE)

    all_patterns = []
    i = 1  # Skip first element (empty or whitespace before first MATCH)
    while i < len(match_clauses):
        keyword = match_clauses[i].strip()
        if i + 1 < len(match_clauses):
            clause_content = match_clauses[i + 1].strip()
            # Parse this MATCH clause
            patterns = parse_match_clause(f"{keyword} {clause_content}")
            all_patterns.extend(patterns)
        i += 2

    # Generate SQL
    sql = generate_sql(all_patterns, config)

    # Add WHERE clause if present
    if where_clause:
        sql += f"\n{where_clause}"

    return sql


def diff_strings(expected: str, actual: str) -> str:
    """Compare two strings using diff, returns diff output."""
    import tempfile
    import subprocess
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmpdir:
        expected_file = Path(tmpdir) / "expected.sql"
        actual_file = Path(tmpdir) / "actual.sql"

        expected_file.write_text(expected)
        actual_file.write_text(actual)

        # Run diff
        result = subprocess.run(
            ["diff", "-c", "10", str(expected_file), str(actual_file)],
            capture_output=True,
            text=True
        )

        return result.stdout if result.returncode != 0 else ""


def run_tests():
    """Run test suite comparing inputs to expected outputs."""
    import os
    from pathlib import Path

    test_dir = Path("tests")
    if not test_dir.exists():
        print("Error: tests/ directory not found")
        sys.exit(1)

    # Find all input files
    input_files = sorted(test_dir.glob("input_*.cypher"))

    if not input_files:
        print("Error: No test input files found in tests/")
        sys.exit(1)

    passed = 0
    failed = 0

    for input_file in input_files:
        # Determine corresponding output file
        test_num = input_file.stem.replace("input_", "")
        output_file = test_dir / f"output_{test_num}.sql"

        if not output_file.exists():
            print(f"⚠️  {input_file.name}: No matching output file")
            failed += 1
            continue

        # Load input and expected output
        cypher_query = input_file.read_text().strip()
        expected_sql = output_file.read_text().strip()

        # Translate
        try:
            actual_sql = translate(cypher_query).strip()

            # Compare using diff
            diff_output = diff_strings(expected_sql, actual_sql)

            if not diff_output:
                print(f"✅ {input_file.name}")
                passed += 1
            else:
                print(f"❌ {input_file.name}")
                print(diff_output)
                failed += 1
        except Exception as e:
            print(f"❌ {input_file.name}: {e}")
            failed += 1

    print(f"\n{passed} passed, {failed} failed")

    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    if "--test" in sys.argv:
        run_tests()
    elif "-f" in sys.argv:
        # Read from file
        try:
            file_idx = sys.argv.index("-f") + 1
            if file_idx >= len(sys.argv):
                print("Error: -f requires a filename argument")
                sys.exit(1)

            filename = sys.argv[file_idx]
            from pathlib import Path
            cypher_query = Path(filename).read_text().strip()
            print(translate(cypher_query))
        except FileNotFoundError:
            print(f"Error: File '{filename}' not found")
            sys.exit(1)
        except Exception as e:
            print(f"Error: {e}")
            sys.exit(1)
    elif len(sys.argv) > 1:
        # Cypher query as argument
        cypher_query = sys.argv[1]
        print(translate(cypher_query))
    else:
        # Interactive mode or example
        example = 'MATCH (a:domain_team)-[r]-(b:domain_sport_event)-[s]-(c:golden_program)'
        print("Example translation:")
        print(f"Cypher: {example}")
        print(f"\nSQL:\n{translate(example)}")
