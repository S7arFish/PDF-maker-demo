/**
 * 任务进度组件
 * SSE 实时流式显示 6 个 Agent 的执行进度
 */

import { Card, Progress, Steps, Typography, Tag, Alert, Space, Button } from 'antd';
import {
  LoadingOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  StopOutlined,
} from '@ant-design/icons';

const { Text, Paragraph } = Typography;

/** Agent 阶段定义 */
const AGENT_STAGES = [
  { key: 'orchestrator', label: '🎯 中控调度', desc: '分析任务需求' },
  { key: 'retrieval', label: '📚 题库检索', desc: '搜索/检索真题' },
  { key: 'ocr', label: '🔍 试卷解析', desc: 'OCR 解析试卷' },
  { key: 'pedagogy', label: '📖 教研编排', desc: '分类与生成解析' },
  { key: 'geometry', label: '📐 几何绘图', desc: '绘制图形与辅助线' },
  { key: 'typesetting', label: '🖨️ 排版生成', desc: '风格克隆与 PDF' },
];

interface Props {
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  message: string;
  currentAgent: string;
  errors: string[];
  pdfUrl: string | null;
  onCancel?: () => void;
  onDownload?: () => void;
  onPreview?: () => void;
}

export default function TaskProgress({
  status,
  progress,
  message,
  currentAgent,
  errors,
  pdfUrl,
  onCancel,
  onDownload,
  onPreview,
}: Props) {
  const currentStageIndex = AGENT_STAGES.findIndex((s) => s.key === currentAgent);
  const safeErrors = errors ?? [];          // 防御：errors 可能为 undefined（旧后端事件缺字段）
  const safeProgress = Number.isFinite(progress) ? progress : 0;

  const getStatusIcon = (stageIndex: number) => {
    if (status === 'failed' && stageIndex === currentStageIndex) {
      return <CloseCircleOutlined style={{ color: '#ff4d4f' }} />;
    }
    if (stageIndex < currentStageIndex || status === 'completed') {
      return <CheckCircleOutlined style={{ color: '#52c41a' }} />;
    }
    if (stageIndex === currentStageIndex && status === 'running') {
      return <LoadingOutlined style={{ color: '#1890ff' }} />;
    }
    return null;
  };

  return (
    <Card
      title={
        <Space>
          生成进度
          <Tag color={status === 'completed' ? 'success' : status === 'failed' ? 'error' : 'processing'}>
            {status === 'pending' && '等待中'}
            {status === 'running' && '生成中'}
            {status === 'completed' && '已完成'}
            {status === 'failed' && '失败'}
          </Tag>
        </Space>
      }
      extra={
        status === 'running' && onCancel && (
          <Button icon={<StopOutlined />} danger size="small" onClick={onCancel}>
            取消
          </Button>
        )
      }
    >
      {/* 总进度条 */}
      <div style={{ marginBottom: 24 }}>
        <Progress
          percent={Math.round(safeProgress)}
          status={status === 'failed' ? 'exception' : status === 'completed' ? 'success' : 'active'}
          strokeColor={{
            '0%': '#108ee9',
            '100%': '#87d068',
          }}
        />
        <Paragraph style={{ marginTop: 8, marginBottom: 0 }}>
          <Text type="secondary">{message}</Text>
        </Paragraph>
      </div>

      {/* Agent 阶段步骤 */}
      <Steps
        direction="vertical"
        size="small"
        current={currentStageIndex >= 0 ? currentStageIndex : 0}
        items={AGENT_STAGES.map((stage, index) => ({
          title: stage.label,
          description:
            index === currentStageIndex ? (
              <Text style={{ color: '#1890ff' }}>{message}</Text>
            ) : (
              <Text type="secondary">{stage.desc}</Text>
            ),
          icon: getStatusIcon(index),
        }))}
      />

      {/* 错误信息 */}
      {safeErrors.length > 0 && (
        <Alert
          type="warning"
          showIcon
          style={{ marginTop: 16 }}
          message="执行过程中的警告"
          description={
            <ul style={{ margin: 0, paddingLeft: 16 }}>
              {safeErrors.map((err, i) => (
                <li key={i}>{String(err)}</li>
              ))}
            </ul>
          }
        />
      )}

      {/* 完成操作 */}
      {status === 'completed' && pdfUrl && (
        <div style={{ marginTop: 24, textAlign: 'center' }}>
          <Space size="large">
            <Button type="primary" size="large" onClick={onPreview}>
              📄 在线预览
            </Button>
            <Button size="large" onClick={onDownload}>
              ⬇️ 下载 PDF
            </Button>
          </Space>
        </div>
      )}
    </Card>
  );
}
