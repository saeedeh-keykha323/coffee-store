const formatter = new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 0 });

export function rialToToman(amountRial: number): number {
  if (!Number.isSafeInteger(amountRial) || amountRial < 0 || amountRial % 10 !== 0) {
    throw new RangeError('مبلغ باید عدد صحیح نامنفی و مضرب ۱۰ ریال باشد.');
  }
  return amountRial / 10;
}

export function formatToman(amountRial: number): string {
  return `${formatter.format(rialToToman(amountRial))} تومان`;
}
