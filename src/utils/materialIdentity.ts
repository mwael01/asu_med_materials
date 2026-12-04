/** Normalize the older scoped IDs used by imported catalogue resources. */
export function canonicalMaterialId(id: string): string {
  const match = /^[a-z]+-([a-f0-9]{24})$/.exec(id);
  return match ? `resource-${match[1]}` : id;
}
