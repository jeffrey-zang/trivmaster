// this is for the results json file
// btw this is not enforced

interface Pack {
  filename: string;
  total_questions: string;
  sets: QuestionSet[];
}

interface QuestionSet {
  title: string;
  description?: string;
  type:
    | "blitz"
    | "set_of"
    | "streak"
    | "jackpot"
    | "splits"
    | "jailbreak"
    | "double_jump"
    | "deep_dive";
  questions: Question[] | QuestionSet[];
  first_pos: number;
  length: number;
}

interface Question {
  number: string;
  verbatim: string;
  question?: string;
  questions?: string[];
  answers: Answer[];
  accepts?: Answer[];
  rejects?: Answer[];
  prompts?: Answer[];
  pronunciations?: string[];
}

interface Answer {
  text: string;
  require: string[];
}
