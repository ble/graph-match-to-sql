#!/usr/bin/env node
/**
 * Cypher to SQL Translator
 *
 * Translates Cypher MATCH queries to SQL for graph-in-relational-DB schema.
 */

interface SqlConfig {
  entityTable: string;
  linkTable: string;
  entityIdCol: string;
  srcEntityIdCol: string;
  dstEntityIdCol: string;
  entityLabelCol: string;
  linkLabelCol: string;
}

const defaultConfig: SqlConfig = {
  entityTable: "entities",
  linkTable: "links",
  entityIdCol: "entity_id",
  srcEntityIdCol: "src_entity_id",
  dstEntityIdCol: "dst_entity_id",
  entityLabelCol: "label",
  linkLabelCol: "label"
};

function quoteValue(value: any): string {
  if (typeof value === 'string') {
    const escaped = value.replace(/'/g, "''");
    return `'${escaped}'`;
  } else if (typeof value === 'boolean') {
    return value.toString().toUpperCase();
  } else {
    return value.toString();
  }
}

function parseProperties(propStr: string): Record<string, any> {
  if (!propStr || propStr.trim() === "{}") {
    return {};
  }

  // Remove outer braces
  propStr = propStr.trim().slice(1, -1);

  const properties: Record<string, any> = {};
  const parts = propStr.split(',');

  for (const part of parts) {
    if (part.includes(':')) {
      const [key, valueStr] = part.split(':', 2);
      const trimmedKey = key.trim();
      let value = valueStr.trim();

      // Parse value type
      if (value.startsWith('"') || value.startsWith("'")) {
        properties[trimmedKey] = value.slice(1, -1);
      } else if (value.toLowerCase() === 'true') {
        properties[trimmedKey] = true;
      } else if (value.toLowerCase() === 'false') {
        properties[trimmedKey] = false;
      } else {
        // Try as number
        if (value.includes('.')) {
          properties[trimmedKey] = parseFloat(value);
        } else {
          const num = parseInt(value);
          properties[trimmedKey] = isNaN(num) ? value : num;
        }
      }
    }
  }

  return properties;
}

interface NodePattern {
  alias: string;
  label: string;
  properties: Record<string, any>;
}

function parseNode(nodeStr: string): NodePattern {
  nodeStr = nodeStr.trim().slice(1, -1); // Remove outer parens

  let alias = "";
  let label = "";
  let properties: Record<string, any> = {};

  // Check for properties first
  let beforeProps = nodeStr;
  if (nodeStr.includes('{')) {
    const [before, propPart] = nodeStr.split('{', 2);
    beforeProps = before;
    properties = parseProperties('{' + propPart);
  }

  // Parse alias and label from the part before properties
  if (beforeProps.includes(':')) {
    const parts = beforeProps.split(':', 2);
    alias = parts[0].trim();
    label = parts[1].trim();
  } else {
    alias = beforeProps.trim();
  }

  return { alias, label, properties };
}

interface EdgePattern {
  alias: string;
  label: string;
  properties: Record<string, any>;
  direction: null | '>' | '<';
}

function parseEdge(edgeStr: string): EdgePattern {
  // Determine direction
  let direction: null | '>' | '<' = null;
  if (edgeStr.startsWith('<')) {
    direction = '<';
    edgeStr = edgeStr.slice(1);
  }

  if (edgeStr.endsWith('>')) {
    if (direction === '<') {
      throw new Error(`Invalid edge pattern: ${edgeStr}`);
    }
    direction = '>';
    edgeStr = edgeStr.slice(0, -1);
  }

  // Remove outer brackets and hyphens
  edgeStr = edgeStr.replace(/^-+/, '').replace(/-+$/, '').trim();

  if (!edgeStr.startsWith('[') || !edgeStr.endsWith(']')) {
    throw new Error(`Invalid edge pattern: ${edgeStr}`);
  }

  edgeStr = edgeStr.slice(1, -1); // Remove brackets

  let alias = "";
  let label = "";
  let properties: Record<string, any> = {};

  // Check for properties first
  let beforeProps = edgeStr;
  if (edgeStr.includes('{')) {
    const [before, propPart] = edgeStr.split('{', 2);
    beforeProps = before;
    properties = parseProperties('{' + propPart);
  }

  // Parse alias and label from the part before properties
  if (beforeProps.includes(':')) {
    const parts = beforeProps.split(':', 2);
    alias = parts[0].trim();
    label = parts[1].trim();
  } else {
    alias = beforeProps.trim();
  }

  return { alias, label, properties, direction };
}

interface Pattern {
  nodes: NodePattern[];
  edges: EdgePattern[];
  isOptional: boolean;
}

function parsePattern(patternStr: string, isOptional: boolean = false): Pattern {
  patternStr = patternStr.trim();

  const nodePattern = /\([^)]+\)/g;
  const edgePattern = /<?\-\[[^\]]+\]-?>?/g;

  const nodes: NodePattern[] = [];
  const edges: EdgePattern[] = [];

  // Find all nodes
  let match;
  while ((match = nodePattern.exec(patternStr)) !== null) {
    nodes.push(parseNode(match[0]));
  }

  // Find all edges
  nodePattern.lastIndex = 0;
  while ((match = edgePattern.exec(patternStr)) !== null) {
    edges.push(parseEdge(match[0]));
  }

  return { nodes, edges, isOptional };
}

function parseMatchClause(matchClause: string): Pattern[] {
  // Check if optional
  const isOptional = matchClause.trim().toUpperCase().startsWith('OPTIONAL');

  // Remove MATCH or OPTIONAL MATCH keyword
  matchClause = matchClause.replace(/^(OPTIONAL\s+)?MATCH\s+/i, '').trim();

  // Split by commas (but not commas inside {} or [])
  const patterns: Pattern[] = [];
  let currentPattern = "";
  let depth = 0;

  for (const char of matchClause) {
    if (char === '{' || char === '[' || char === '(') {
      depth++;
    } else if (char === '}' || char === ']' || char === ')') {
      depth--;
    } else if (char === ',' && depth === 0) {
      if (currentPattern.trim()) {
        patterns.push(parsePattern(currentPattern.trim(), isOptional));
      }
      currentPattern = "";
      continue;
    }

    currentPattern += char;
  }

  // Add last pattern
  if (currentPattern.trim()) {
    patterns.push(parsePattern(currentPattern.trim(), isOptional));
  }

  return patterns;
}

function generatePropertyChecks(alias: string, properties: Record<string, any>): string {
  if (Object.keys(properties).length === 0) {
    return "";
  }

  const checks = Object.entries(properties).map(([key, value]) =>
    `${alias}.${key} = ${quoteValue(value)}`
  );

  return checks.join(" AND ");
}

function formatOnClause(conditions: string[]): string {
  if (conditions.length === 0) {
    return "()";
  }

  if (conditions.length === 1) {
    return `(\n  ${conditions[0]}\n)`;
  }

  // Multiple conditions - join with AND on separate lines
  return `(\n  ${conditions.join(" AND\n  ")}\n)`;
}

function generateSql(patterns: Pattern[], config: SqlConfig = defaultConfig): string {
  const sqlParts: string[] = [];
  let isFirstEntity = true;
  const nodeConstraintsInJoins = new Set<string>();

  for (const pattern of patterns) {
    const { nodes, edges, isOptional } = pattern;

    // Process pattern as sequence: node, edge, node, edge, node...
    for (let i = 0; i < nodes.length; i++) {
      const node = nodes[i];
      const nodeAlias = node.alias;

      if (isFirstEntity) {
        // First node overall - FROM with no conditions
        sqlParts.push(`FROM ${config.entityTable} ${nodeAlias}`);
        isFirstEntity = false;
        // Don't add to nodeConstraintsInJoins yet - constraints go in first link join
      }

      if (i > 0) {
        // Subsequent nodes in this pattern - need edge connection
        const edge = edges[i - 1];
        const prevNode = nodes[i - 1];
        const prevAlias = prevNode.alias;

        // Build link join conditions
        const joinType = isOptional ? "LEFT JOIN" : "JOIN";
        const linkConditions: string[] = [];

        // Add link direction conditions FIRST
        if (edge.direction === null) {
          // Undirected
          linkConditions.push(
            `(${edge.alias}.${config.srcEntityIdCol} = ${prevAlias}.${config.entityIdCol} ` +
            `or ${edge.alias}.${config.dstEntityIdCol} = ${prevAlias}.${config.entityIdCol})`
          );
        } else if (edge.direction === '>') {
          linkConditions.push(`${edge.alias}.${config.srcEntityIdCol} = ${prevAlias}.${config.entityIdCol}`);
        } else if (edge.direction === '<') {
          linkConditions.push(`${edge.alias}.${config.dstEntityIdCol} = ${prevAlias}.${config.entityIdCol}`);
        }

        // Then add previous node's constraints if not yet included
        if (!nodeConstraintsInJoins.has(prevAlias)) {
          if (prevNode.label) {
            linkConditions.push(`${prevAlias}.${config.entityLabelCol}='${prevNode.label}'`);
          }
          const prevProps = generatePropertyChecks(prevAlias, prevNode.properties);
          if (prevProps) {
            linkConditions.push(prevProps);
          }
          nodeConstraintsInJoins.add(prevAlias);
        }

        // Add link label and properties
        if (edge.label) {
          linkConditions.push(`${edge.alias}.${config.linkLabelCol}='${edge.label}'`);
        }
        const edgeProps = generatePropertyChecks(edge.alias, edge.properties);
        if (edgeProps) {
          linkConditions.push(edgeProps);
        }

        sqlParts.push(`${joinType} ${config.linkTable} ${edge.alias} ON ${formatOnClause(linkConditions)}`);

        // Build entity join for current node
        const entityConditions: string[] = [];

        // Add connection to link FIRST
        if (edge.direction === null) {
          entityConditions.push(
            `(${nodeAlias}.${config.entityIdCol} = ${edge.alias}.${config.srcEntityIdCol} ` +
            `or ${nodeAlias}.${config.entityIdCol} = ${edge.alias}.${config.dstEntityIdCol})`
          );
        } else if (edge.direction === '>') {
          entityConditions.push(`${nodeAlias}.${config.entityIdCol} = ${edge.alias}.${config.dstEntityIdCol}`);
        } else if (edge.direction === '<') {
          entityConditions.push(`${nodeAlias}.${config.entityIdCol} = ${edge.alias}.${config.srcEntityIdCol}`);
        }

        // Then add node label and properties
        if (node.label) {
          entityConditions.push(`${nodeAlias}.${config.entityLabelCol}='${node.label}'`);
        }
        const nodeProps = generatePropertyChecks(nodeAlias, node.properties);
        if (nodeProps) {
          entityConditions.push(nodeProps);
        }

        sqlParts.push(`${joinType} ${config.entityTable} ${nodeAlias} ON ${formatOnClause(entityConditions)}`);
        nodeConstraintsInJoins.add(nodeAlias);
      }
    }
  }

  return sqlParts.join("\n");
}

export function translate(cypherQuery: string, config: SqlConfig = defaultConfig): string {
  // Extract all MATCH/OPTIONAL MATCH clauses and WHERE clause
  let whereClause = "";
  let matchPart = cypherQuery;

  // Case-insensitive WHERE search
  const whereMatch = cypherQuery.match(/\bWHERE\b/i);
  if (whereMatch && whereMatch.index !== undefined) {
    matchPart = cypherQuery.slice(0, whereMatch.index).trim();
    whereClause = cypherQuery.slice(whereMatch.index).trim();
  }

  // Find all MATCH and OPTIONAL MATCH clauses
  const matchClauses = matchPart.split(/\b(OPTIONAL\s+MATCH|MATCH)\b/i);

  const allPatterns: Pattern[] = [];
  for (let i = 1; i < matchClauses.length; i += 2) {
    const keyword = matchClauses[i].trim();
    if (i + 1 < matchClauses.length) {
      const clauseContent = matchClauses[i + 1].trim();
      const patterns = parseMatchClause(`${keyword} ${clauseContent}`);
      allPatterns.push(...patterns);
    }
  }

  // Generate SQL
  let sql = generateSql(allPatterns, config);

  // Add WHERE clause if present
  if (whereClause) {
    sql += `\n${whereClause}`;
  }

  return sql;
}

// For Node.js usage
if (require.main === module) {
  const example = 'MATCH (a:domain_team)-[r]-(b:domain_sport_event)-[s]-(c:golden_program)';
  console.log("Example translation:");
  console.log(`Cypher: ${example}`);
  console.log(`\nSQL:\n${translate(example)}`);
}
