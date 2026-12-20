import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, it, expect, vi } from 'vitest';
import { ProductsPage } from '../src/pages/products/ProductsPage';
import { catalogApi } from '../src/services/api/catalog';
vi.mock('../src/services/api/catalog',()=>({catalogApi:{products:vi.fn().mockResolvedValue({data:{results:[],count:0,next:null,previous:null}}),categories:vi.fn().mockResolvedValue({data:{results:[]}})}}));
describe('catalog',()=>{it('applies search and resets the page',async()=>{render(<MemoryRouter><ProductsPage/></MemoryRouter>);fireEvent.change(screen.getByLabelText('جست‌وجو'),{target:{value:'coffee'}});await vi.waitFor(()=>expect(catalogApi.products).toHaveBeenCalledWith(expect.objectContaining({search:'coffee',page:1})));});});
