/** The first letters of the first two names, for an avatar. */
export function initials(fullName: string): string {
  return fullName.split(" ").filter(Boolean)
    .slice(0, 2).map((name) => name[0]).join("");
}
