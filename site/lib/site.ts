export const REPO = "https://github.com/Krish-jain20/Fine-tuning";
export const MODEL = "https://huggingface.co/krishjain2020/qwen2.5-coder-1.5b-text-to-sql-lora";
export const BASE_MODEL = "https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct";
export const SPIDER = "https://yale-lily.github.io/spider";

export const file = (path: string) => `${REPO}/blob/main/${path}`;

/** Always worked out from counts: rounding a rounded share can turn 72.1% into 72.2%. */
export const percent = (part: number, whole: number) => `${((100 * part) / whole).toFixed(1)}%`;

/**
 * For intervals and gains, which are stored to four decimals. A final 5 rounds to the even digit,
 * as in Python, so that 0.5725 reads 57.2 here, in the README and on the model card.
 */
export const points = (share: number) => {
  const hundredths = Math.round(share * 10_000);
  const tenths = Math.floor(hundredths / 10);
  const rest = hundredths % 10;
  const roundUp = rest > 5 || (rest === 5 && tenths % 2 === 1);
  return ((tenths + (roundUp ? 1 : 0)) / 10).toFixed(1);
};

export const count = (value: number) => value.toLocaleString("en-US");
