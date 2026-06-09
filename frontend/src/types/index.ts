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

/** LLM 提供商 */
export type LLMProvider = 'anthropic' | 'openai' | 'deepseek' | 'ollama' | 'google' | 'mimo' | 'custom';

/** 应用配置（来自后端 /api/v1/config） */
export interface AppConfig {
  llm_provider: LLMProvider;
  llm_model: string;
  llm_temperature: number;
  llm_max_tokens: number;
  anthropic_api_key: string;
  openai_api_key: string;
  deepseek_api_key: string;
  google_api_key: string;
  mimo_api_key: string;
  custom_provider_name: string;
  custom_api_key: string;
  custom_base_url: string;
  tavily_api_key: string;
  mathpix_app_id: string;
  mathpix_app_key: string;
  host: string;
  port: number;
}

/** 配置更新请求（所有字段可选） */
export interface AppConfigUpdate {
  llm_provider?: LLMProvider;
  llm_model?: string;
  llm_temperature?: number;
  llm_max_tokens?: number;
  anthropic_api_key?: string;
  openai_api_key?: string;
  deepseek_api_key?: string;
  google_api_key?: string;
  mimo_api_key?: string;
  custom_provider_name?: string;
  custom_api_key?: string;
  custom_base_url?: string;
  tavily_api_key?: string;
  mathpix_app_id?: string;
  mathpix_app_key?: string;
  host?: string;
  port?: number;
}
