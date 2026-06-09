/**
 * 后端 API 客户端
 */

import axios from 'axios';
import type {
  CreateTaskRequest,
  TaskResponse,
  UploadResponse,
  SSEProgressEvent,
  SSECompleteEvent,
  AppConfig,
  AppConfigUpdate,
} from '../types';

// 开发环境通过 vite proxy 转发，生产环境直连
const BASE_URL = '';

const client = axios.create({
  baseURL: BASE_URL,
  timeout: 30000,
});

// ===== 任务管理 =====

export async function createTask(req: CreateTaskRequest): Promise<TaskResponse> {
  const { data } = await client.post<TaskResponse>('/api/v1/tasks', req);
  return data;
}

export async function getTask(taskId: string): Promise<TaskResponse> {
  const { data } = await client.get<TaskResponse>(`/api/v1/tasks/${taskId}`);
  return data;
}

export async function cancelTask(taskId: string): Promise<void> {
  await client.delete(`/api/v1/tasks/${taskId}`);
}

// ===== 文件上传 =====

export async function uploadPaper(file: File): Promise<UploadResponse> {
  const form = new FormData();
  form.append('file', file);
  const { data } = await client.post<UploadResponse>('/api/v1/upload/paper', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

export async function uploadTemplate(file: File): Promise<UploadResponse> {
  const form = new FormData();
  form.append('file', file);
  const { data } = await client.post<UploadResponse>('/api/v1/upload/template', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

export async function uploadLocalDB(file: File): Promise<{ added: number; duplicates: number; message: string }> {
  const form = new FormData();
  form.append('file', file);
  const { data } = await client.post('/api/v1/upload/local-db', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

// ===== SSE 流式进度 =====

export function subscribeTaskProgress(
  taskId: string,
  onProgress: (event: SSEProgressEvent) => void,
  onComplete: (event: SSECompleteEvent) => void,
  onError?: (error: Event) => void,
): () => void {
  const eventSource = new EventSource(`${BASE_URL}/api/v1/tasks/${taskId}/stream`);

  eventSource.addEventListener('progress', (e: MessageEvent) => {
    try {
      const data = JSON.parse(e.data) as SSEProgressEvent;
      onProgress(data);
    } catch {
      // ignore parse error
    }
  });

  eventSource.addEventListener('complete', (e: MessageEvent) => {
    try {
      const data = JSON.parse(e.data) as SSECompleteEvent;
      onComplete(data);
    } catch {
      // ignore parse error
    }
    eventSource.close();
  });

  eventSource.addEventListener('error', (e: Event) => {
    onError?.(e);
    eventSource.close();
  });

  // 返回取消函数
  return () => eventSource.close();
}

// ===== 下载 / 预览 URL =====

export function getPDFPreviewUrl(taskId: string): string {
  return `${BASE_URL}/api/v1/tasks/${taskId}/preview`;
}

export function getPDFDownloadUrl(taskId: string): string {
  return `${BASE_URL}/api/v1/tasks/${taskId}/download`;
}

// ===== 配置管理 =====

export async function getConfig(): Promise<AppConfig> {
  const { data } = await client.get<AppConfig>('/api/v1/config');
  return data;
}

export async function updateConfig(updates: AppConfigUpdate): Promise<AppConfig> {
  const { data } = await client.put<AppConfig>('/api/v1/config', updates);
  return data;
}
