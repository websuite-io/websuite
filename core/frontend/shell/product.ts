/**
 * Welches Produkt läuft - wie `resolve_product` in `core/backend/registry/activation.py`. Der Core
 * nennt keinen Produktnamen: ohne Angabe das einzige unter `products/`, sonst der Name oder ein
 * früherer Name aus `aliases` (`products/websuite` hieß bis 23.10.2026 `modulstack_app`).
 */
export interface ProductJson {
  name: string;
  aliases?: string[];
  modules: string[];
  extensions?: string[];
}

export function findProduct(products: Record<string, ProductJson>, wanted: string | undefined): ProductJson | undefined {
  const all = Object.values(products);
  if (!wanted) return all.length === 1 ? all[0] : undefined;
  return all.find((p) => p.name === wanted) ?? all.find((p) => p.aliases?.includes(wanted));
}

/**
 * Die Erweiterungen des laufenden Produkts (`products/<produkt>/extensions/<name>/`) aus allen, die
 * im Bündel liegen - mit ihrer Kennung `<produkt>.<name>`. Die anderer Produkte bleiben liegen.
 */
export function productExtensions<T>(found: Record<string, T>, product: ProductJson): [string, T][] {
  const prefix = `/products/${product.name}/extensions/`;
  return Object.entries(found)
    .filter(([path]) => path.startsWith(prefix))
    .map(([path, value]) => [`${product.name}.${path.slice(prefix.length).split('/')[0]}`, value]);
}
