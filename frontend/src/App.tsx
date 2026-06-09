/**
 * 主应用 — AI 初中数学教案生成系统
 * 布局：左侧表单 + 右侧进度/预览
 */

import React, { useState, useCallback, useRef } from 'react';
import { Layout, Typography, Space, ConfigProvider, theme, Button, Tooltip, App as AntdApp } from 'antd';
import { BookOutlined, SettingOutlined } from '@ant-design/icons';
import zhCN from 'antd/locale/zh_CN';

import TaskForm from './components/TaskForm';
import TaskProgress from './components/TaskProgress';
import PDFPreview from './components/PDFPreview';
import SettingsModal from './components/SettingsModal';
import type { CreateTaskRequest, SSEProgressEvent, SSECompleteEvent } from './types';
import {
  createTask,
  cancelTask,
  subscribeTaskProgress,
  getPDFPreviewUrl,
  getPDFDownloadUrl,
} from './services/api';

const { Header, Content } = Layout;
const { Title } = Typography;

interface TaskState {
  taskId: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  message: string;
  currentAgent: string;
  errors: string[];
  pdfUrl: string | null;
}

class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  { hasError: boolean; message: string }
> {
  state = { hasError: false, message: '' };

  static getDerivedStateFromError(error: unknown) {
    return { hasError: true, message: error instanceof Error ? error.message : String(error) };
  }

  componentDidCatch(error: unknown, info: unknown) {
    // 打印真实错误，便于排查（生产可接入日志服务）
    console.error('[ErrorBoundary] 渲染异常:', error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{ padding: 40, textAlign: 'center' }}>
          <p style={{ fontSize: 16, marginBottom: 8 }}>页面渲染出错，请刷新重试</p>
          {this.state.message && (
            <pre
              style={{
                display: 'inline-block',
                maxWidth: 720,
                textAlign: 'left',
                whiteSpace: 'pre-wrap',
                color: '#cf1322',
                background: '#fff1f0',
                border: '1px solid #ffccc7',
                borderRadius: 6,
                padding: '8px 12px',
                marginBottom: 16,
                fontSize: 12,
              }}
            >
              {this.state.message}
            </pre>
          )}
          <div>
            <button onClick={() => window.location.reload()}>刷新页面</button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

function AppContent() {
  const { message } = AntdApp.useApp();
  const [task, setTask] = useState<TaskState | null>(null);
  const [showPreview, setShowPreview] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const unsubscribeRef = useRef<(() => void) | null>(null);

  const handleCreateTask = useCallback(async (req: CreateTaskRequest) => {
    setSubmitting(true);
    try {
      const result = await createTask(req);
      const initialState: TaskState = {
        taskId: result.task_id,
        status: result.status as TaskState['status'],
        progress: result.progress,
        message: result.message,
        currentAgent: '',
        errors: [],
        pdfUrl: null,
      };
      setTask(initialState);
      setShowPreview(false);

      // 订阅 SSE 进度
      const unsub = subscribeTaskProgress(
        result.task_id,
        (event: SSEProgressEvent) => {
          setTask((prev) =>
            prev
              ? {
                  ...prev,
                  status: event.status as TaskState['status'],
                  progress: event.progress,
                  message: event.message,
                  currentAgent: event.agent,
                }
              : prev,
          );
        },
        (event: SSECompleteEvent) => {
          setTask((prev) =>
            prev
              ? {
                  ...prev,
                  status: event.status as TaskState['status'],
                  progress: event.progress,
                  message: event.message,
                  pdfUrl: event.pdf_url,
                  errors: event.errors ?? [],
                }
              : prev,
          );
          if (event.status === 'completed') {
            message.success('教案 PDF 生成完成！');
          } else {
            message.error('生成失败，请查看错误信息');
          }
        },
        () => {
          // SSE 连接断开
          setTask((prev) =>
            prev ? { ...prev, message: '连接断开，正在重试...' } : prev,
          );
        },
      );

      unsubscribeRef.current = unsub;
      message.success('任务已创建，正在生成...');
    } catch (err: any) {
      message.error(`任务创建失败: ${err.response?.data?.detail || err.message}`);
    } finally {
      setSubmitting(false);
    }
  }, [message]);

  const handleCancel = useCallback(async () => {
    if (!task) return;
    try {
      await cancelTask(task.taskId);
      unsubscribeRef.current?.();
      setTask((prev) =>
        prev ? { ...prev, status: 'failed', message: '任务已取消' } : prev,
      );
      message.info('任务已取消');
    } catch {
      message.error('取消失败');
    }
  }, [task, message]);

  const handlePreview = useCallback(() => {
    setShowPreview(true);
  }, []);

  const handleDownload = useCallback(() => {
    if (!task?.taskId) return;
    window.open(getPDFDownloadUrl(task.taskId), '_blank');
  }, [task]);

  return (
    <Layout style={{ minHeight: '100vh', background: '#f0f2f5' }}>
      {/* 顶栏 */}
      <Header
        style={{
          background: '#fff',
          padding: '0 24px',
          display: 'flex',
          alignItems: 'center',
          borderBottom: '1px solid #e8e8e8',
          boxShadow: '0 1px 4px rgba(0,0,0,0.05)',
        }}
      >
        <Space>
          <BookOutlined style={{ fontSize: 24, color: '#1890ff' }} />
          <Title level={4} style={{ margin: 0 }}>
            AI 初中数学教案生成系统
          </Title>
        </Space>
        <Tooltip title="系统设置">
          <Button
            type="text"
            icon={<SettingOutlined style={{ fontSize: 18 }} />}
            onClick={() => setSettingsOpen(true)}
            style={{ marginLeft: 'auto' }}
          />
        </Tooltip>
      </Header>

      {/* 主内容 */}
      <Content style={{ padding: '24px', maxWidth: 1400, margin: '0 auto', width: '100%' }}>
        {showPreview && task?.pdfUrl ? (
          <PDFPreview
            pdfUrl={getPDFPreviewUrl(task.taskId)}
            downloadUrl={getPDFDownloadUrl(task.taskId)}
            title="数学学案"
            onClose={() => setShowPreview(false)}
          />
        ) : (
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: task ? '420px 1fr' : '1fr',
              gap: 24,
              alignItems: 'start',
            }}
          >
            {/* 左侧：任务表单 */}
            <TaskForm onSubmit={handleCreateTask} loading={submitting} />

            {/* 右侧：进度展示 */}
            {task && (
              <TaskProgress
                status={task.status}
                progress={task.progress}
                message={task.message}
                currentAgent={task.currentAgent}
                errors={task.errors}
                pdfUrl={task.pdfUrl}
                onCancel={handleCancel}
                onDownload={handleDownload}
                onPreview={handlePreview}
              />
            )}
          </div>
        )}
      </Content>

      {/* 设置弹窗 */}
      <SettingsModal open={settingsOpen} onClose={() => setSettingsOpen(false)} />
    </Layout>
  );
}

export default function App() {
  return (
    <ConfigProvider locale={zhCN} theme={{ algorithm: theme.defaultAlgorithm }}>
      <AntdApp>
        <ErrorBoundary>
          <AppContent />
        </ErrorBoundary>
      </AntdApp>
    </ConfigProvider>
  );
}
