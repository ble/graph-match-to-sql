FROM entities a
JOIN links r ON (
  a.label='User' AND
r.src_entity_id = a.entity_id)
JOIN entities b ON (
  b.label='Account' AND
b.entity_id = r.dst_entity_id)
LEFT JOIN links s ON (
  s.src_entity_id = b.entity_id)
LEFT JOIN entities c ON (
  c.label='Profile' AND
c.entity_id = s.dst_entity_id)
LEFT JOIN links t ON (
  t.src_entity_id = c.entity_id)
LEFT JOIN entities d ON (
  d.label='Avatar' AND
d.entity_id = t.dst_entity_id)
