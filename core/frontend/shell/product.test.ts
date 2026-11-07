import { describe, expect, it } from 'vitest';
import { findProduct, productExtensions } from './product.ts';

describe('Produkt im Frontend', () => {
  it('wie resolve_product: das einzige, sonst Name oder früherer Name', () => {
    const one = { '/products/websuite/product.json': { name: 'websuite', aliases: ['modulstack_app'], modules: [] } };
    expect(findProduct(one, '')?.name).toBe('websuite');
    expect(findProduct(one, 'modulstack_app')?.name).toBe('websuite');
    expect(findProduct(one, 'anderes')).toBeUndefined();
    expect(findProduct({ ...one, '/products/b/product.json': { name: 'b', modules: [] } }, '')).toBeUndefined();
  });
});

describe('productExtensions', () => {
  it('nimmt nur die Erweiterungen des laufenden Produkts, mit ihrer Kennung', () => {
    const found = {
      '/products/websuite/extensions/marke/frontend/extension.ts': 'a',
      '/products/starter/extensions/marke/frontend/extension.ts': 'b'
    };
    expect(productExtensions(found, { name: 'websuite', modules: [] })).toEqual([['websuite.marke', 'a']]);
  });
});
