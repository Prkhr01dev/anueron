/** Words of a contact, a caller or a business. Hindi is marked, so it is read and set as Hindi. */
export function PlainText({ text }: { text: string }) {
  return /\p{Script=Devanagari}/u.test(text) ? <span lang="hi">{text}</span> : text;
}
