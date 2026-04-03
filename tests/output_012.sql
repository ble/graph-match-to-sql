FROM entities x
JOIN links rel ON (
  x.label='Customer' AND
rel.src_entity_id = x.entity_id)
JOIN entities y ON (
  y.label='Order' AND
y.entity_id = rel.dst_entity_id)
LEFT JOIN links link ON (
  link.dst_entity_id = y.entity_id)
LEFT JOIN entities z ON (
  z.label='Payment' AND
z.entity_id = link.src_entity_id)
