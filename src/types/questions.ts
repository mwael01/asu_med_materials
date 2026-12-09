export interface QuestionBankRef {
  id: string;
  title: string;
  url: string;
  count: number;
  source?: string;
  teacher?: string;
  subject?: string;
}

export interface QuestionChoice {
  text?: string;
  image?: string;
}

export interface StudyQuestion extends QuestionChoice {
  id: string;
  choices: QuestionChoice[];
  answer: number;
  explanation?: string;
  source?: string;
}
