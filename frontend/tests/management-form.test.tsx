import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { ManagementSection } from '../src/pages/manage/Management';
import { manage } from '../src/services/api/manage';
vi.mock('../src/services/api/manage',()=>({manage:{get:vi.fn(),post:vi.fn(),patch:vi.fn()}}));
const mount=()=>render(<MemoryRouter initialEntries={['/manage/products']}><Routes><Route path="/manage/:section" element={<ManagementSection/>}/></Routes></MemoryRouter>);
describe('management product form',()=>{
 beforeEach(()=>{vi.clearAllMocks();vi.mocked(manage.get).mockImplementation(async (path:string)=>({data:{results:path==='categories/'?[{id:1,name:'قهوه'}]:[],next:null,previous:null}}) as any);});
 it('offers category and product type choices and displays field errors',async()=>{
  vi.mocked(manage.post).mockRejectedValue({response:{data:{error:{message:'اطلاعات ارسال‌شده معتبر نیست.',details:{slug:['شناسه تکراری است.']}}}}});
  mount();fireEvent.click(screen.getByRole('button',{name:'افزودن'}));
  await screen.findByRole('option',{name:'قهوه'});
  fireEvent.change(screen.getByLabelText('دسته‌بندی *'),{target:{value:'1'}});
  fireEvent.change(screen.getByLabelText('نام *'),{target:{value:'روبوستا'}});
  fireEvent.change(screen.getByLabelText('شناسه لاتین *'),{target:{value:'robusta'}});
  fireEvent.change(screen.getByLabelText('توضیحات *'),{target:{value:'قهوه'}});
  fireEvent.click(screen.getByRole('button',{name:'ذخیره'}));
  await screen.findByText('شناسه تکراری است.');
  await waitFor(()=>expect(manage.post).toHaveBeenCalledWith('products/',expect.objectContaining({category:1,product_type:'coffee',is_active:true})));
 });
});
