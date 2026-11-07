/**
 * Text matching shared by every list page.
 *
 * Every term has to match somewhere in the row, in any order -- so "next inst"
 * finds an installed Nextcloud. Splitting on whitespace beats a single
 * substring check, which would fail as soon as the words appear in a different
 * order than the user typed them.
 */
export function matchesQuery(haystack: string, query: string): boolean {
	const terms = query.toLowerCase().split(/\s+/).filter(Boolean);
	if (terms.length === 0) return true;

	const text = haystack.toLowerCase();
	return terms.every((term) => text.includes(term));
}

export function filterItems<T>(items: T[], query: string, searchText: (item: T) => string): T[] {
	if (!query.trim()) return items;
	return items.filter((item) => matchesQuery(searchText(item), query));
}
