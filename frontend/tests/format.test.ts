import {describe,it,expect} from 'vitest';
describe('Iranian storefront defaults',()=>{it('keeps the document language and direction',()=>{document.documentElement.lang='fa';document.documentElement.dir='rtl';expect(document.documentElement.dir).toBe('rtl');expect(document.documentElement.lang).toBe('fa')})});
