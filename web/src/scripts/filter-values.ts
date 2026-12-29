/** The ids in a field that takes several, separated by commas. */
export function splitIds(text: string): string[] {
  return text
    .split(",")
    .map((id) => id.trim())
    .filter(Boolean);
}

/** What is wrong with the ids of a field, or nothing. An id that is not suggested matches no record. */
export function idsProblem(text: string, suggested: Set<string>): string {
  const unknown = splitIds(text).filter((id) => !suggested.has(id));
  if (!unknown.length) return "";
  return `No record has ${unknown.join(" or ")} here, so it is not in the request. Pick a suggested id.`;
}

/** What to write in a number field that has something else. */
export function numberProblem(min: string, max: string): string {
  return `This value is not in the request. Write a whole number from ${min} to ${max}.`;
}
