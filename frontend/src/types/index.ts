/** 前端 TypeScript 类型定义 */

export interface CreateTaskRequest {
  mode: 'web_search' | 'local_db' | 'ocr_upload';
  grade: string;
  topic: string;
  difficulty: 'easy' | 'medium' | 'hard';
  question_count: number;
  paper_file_id?: string;
  template_file_ids?: string[];
  title?: string;
}

export interface TaskResponse {
  task_id: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  message: string;
  created_at: string;
  output_pdf_path: string | null;
  errors: string[];
}

export interface UploadResponse {
  file_id: string;
  filename: string;
  size_kb: number;
  message: string;
}

export interface SSEProgressEvent {
  task_id: string;
  agent: string;
  progress: number;
  message: string;
  status: string;
}

export interface SSECompleteEvent {
  task_id: string;
  status: 'completed' | 'failed';
  progress: number;
  message: string;
  pdf_url: string | null;
  errors: string[];
}

export type DataSourceMode = 'web_search' | 'local_db' | 'ocr_upload';
