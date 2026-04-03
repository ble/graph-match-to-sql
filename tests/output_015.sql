FROM entities a
JOIN links r ON (
  a.label='Person' AND
a.name = 'Alice' AND
(a.entity_id = r.src_entity_id or a.entity_id = r.dst_entity_id) AND
r.type = 'friend')
JOIN entities b ON (
  b.label='Person' AND
b.age = 25 AND
(b.entity_id = r.src_entity_id or b.entity_id = r.dst_entity_id))
