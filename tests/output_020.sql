FROM entities a
JOIN links r ON (
  a.label='Person' AND
r.src_entity_id = a.entity_id AND
r.label='LIVES_IN')
JOIN entities b ON (
  b.label='City' AND
b.entity_id = r.dst_entity_id)
JOIN links s ON (
  s.src_entity_id = b.entity_id AND
s.label='LOCATED_IN')
JOIN entities c ON (
  c.label='Country' AND
c.entity_id = s.dst_entity_id)
