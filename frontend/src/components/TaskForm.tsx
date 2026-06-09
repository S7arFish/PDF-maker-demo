/**
 * 任务创建表单
 * 包含：数据源选择、文件上传、参数配置
 */

import { useState, useCallback } from 'react';
import {
  Form,
  Input,
  Select,
  Slider,
  Button,
  Upload,
  Radio,
  Card,
  Space,
  message,
  Divider,
} from 'antd';
import {
  UploadOutlined,
  SearchOutlined,
  DatabaseOutlined,
  FileTextOutlined,
  RocketOutlined,
} from '@ant-design/icons';
import type { CreateTaskRequest, DataSourceMode } from '../types';
import { uploadPaper, uploadTemplate } from '../services/api';

interface Props {
  onSubmit: (req: CreateTaskRequest) => void;
  loading: boolean;
}

export default function TaskForm({ onSubmit, loading }: Props) {
  const [form] = Form.useForm();
  const [mode, setMode] = useState<DataSourceMode>('web_search');
  const [questionCount, setQuestionCount] = useState(10);
  const [paperFileId, setPaperFileId] = useState<string>('');
  const [templateFileIds, setTemplateFileIds] = useState<string[]>([]);
  const [paperUploading, setPaperUploading] = useState(false);
  const [templateUploading, setTemplateUploading] = useState(false);

  const handlePaperUpload = useCallback(async (file: File) => {
    setPaperUploading(true);
    try {
      const result = await uploadPaper(file);
      setPaperFileId(result.file_id);
      message.success(`试卷上传成功: ${result.filename} (${result.size_kb} KB)`);
    } catch (err: any) {
      message.error(`试卷上传失败: ${err.response?.data?.detail || err.message}`);
    } finally {
      setPaperUploading(false);
    }
    return false; // 阻止 antd 默认上传
  }, []);

  const handleTemplateUpload = useCallback(async (file: File) => {
    setTemplateUploading(true);
    try {
      const result = await uploadTemplate(file);
      setTemplateFileIds((prev) => [...prev, result.file_id]);
      message.success(`模板上传成功: ${result.filename}`);
    } catch (err: any) {
      message.error(`模板上传失败: ${err.response?.data?.detail || err.message}`);
    } finally {
      setTemplateUploading(false);
    }
    return false;
  }, []);

  const handleSubmit = () => {
    form.validateFields().then((values) => {
      const req: CreateTaskRequest = {
        mode: values.mode,
        grade: values.grade,
        topic: values.topic,
        difficulty: values.difficulty,
        question_count: values.question_count,
        title: values.title || '',
      };

      if (values.mode === 'ocr_upload') {
        if (!paperFileId) {
          message.warning('请先上传试卷文件');
          return;
        }
        req.paper_file_id = paperFileId;
      }

      if (templateFileIds.length > 0) {
        req.template_file_ids = templateFileIds;
      }

      onSubmit(req);
    });
  };

  const modeOptions = [
    {
      value: 'web_search',
      label: (
        <Space>
          <SearchOutlined />
          联网搜索真题
        </Space>
      ),
    },
    {
      value: 'local_db',
      label: (
        <Space>
          <DatabaseOutlined />
          本地题库抽取
        </Space>
      ),
    },
    {
      value: 'ocr_upload',
      label: (
        <Space>
          <FileTextOutlined />
          上传试卷解析
        </Space>
      ),
    },
  ];

  return (
    <Card
      title={
        <Space>
          <RocketOutlined />
          创建教案生成任务
        </Space>
      }
      style={{ height: '100%' }}
    >
      <Form
        form={form}
        layout="vertical"
        initialValues={{
          mode: 'web_search',
          grade: '初二',
          difficulty: 'medium',
          question_count: 10,
        }}
        onValuesChange={(changedValues) => {
          if (changedValues.question_count !== undefined) {
            setQuestionCount(changedValues.question_count);
          }
        }}
        size="middle"
      >
        {/* 数据源 */}
        <Form.Item name="mode" label="数据获取方式" rules={[{ required: true }]}>
          <Radio.Group
            optionType="button"
            buttonStyle="solid"
            onChange={(e) => setMode(e.target.value)}
          >
            {modeOptions.map((opt) => (
              <Radio.Button key={opt.value} value={opt.value}>
                {opt.label}
              </Radio.Button>
            ))}
          </Radio.Group>
        </Form.Item>

        {/* OCR 试卷上传 */}
        {mode === 'ocr_upload' && (
          <Form.Item label="上传试卷（PDF/图片）" required>
            <Upload
              accept=".pdf,.png,.jpg,.jpeg,.webp"
              maxCount={1}
              beforeUpload={handlePaperUpload}
              showUploadList={true}
            >
              <Button icon={<UploadOutlined />} loading={paperUploading}>
                选择试卷文件
              </Button>
            </Upload>
          </Form.Item>
        )}

        {/* 基本参数 */}
        <Form.Item name="grade" label="年级" rules={[{ required: true }]}>
          <Select
            options={[
              { value: '初一', label: '初一' },
              { value: '初二', label: '初二' },
              { value: '初三', label: '初三' },
            ]}
          />
        </Form.Item>

        <Form.Item
          name="topic"
          label="知识点 / 主题"
          rules={[{ required: true, message: '请输入知识点' }]}
        >
          <Input placeholder="如：全等三角形、勾股定理、一次函数" />
        </Form.Item>

        <Form.Item name="difficulty" label="难度偏好">
          <Select
            options={[
              { value: 'easy', label: '★ 基础' },
              { value: 'medium', label: '★★ 中等' },
              { value: 'hard', label: '★★★ 提高' },
            ]}
          />
        </Form.Item>

        <Form.Item name="question_count" label={`题目数量：${questionCount} 题`}>
          <Slider min={3} max={40} marks={{ 3: '3', 10: '10', 20: '20', 40: '40' }} />
        </Form.Item>

        <Form.Item name="title" label="学案标题（可选）">
          <Input placeholder="留空则自动生成" />
        </Form.Item>

        <Divider />

        {/* 风格模板上传 */}
        <Form.Item label="风格参考模板（可选，可多选）">
          <Upload
            accept=".pdf"
            maxCount={3}
            beforeUpload={handleTemplateUpload}
            showUploadList={true}
          >
            <Button icon={<UploadOutlined />} loading={templateUploading}>
              上传排版参考 PDF
            </Button>
          </Upload>
          <div style={{ fontSize: 12, color: '#999', marginTop: 4 }}>
            上传你之前做好的学案 PDF，系统会学习其排版风格
          </div>
        </Form.Item>

        {/* 提交 */}
        <Form.Item>
          <Button
            type="primary"
            size="large"
            block
            icon={<RocketOutlined />}
            loading={loading}
            onClick={handleSubmit}
          >
            开始生成教案
          </Button>
        </Form.Item>
      </Form>
    </Card>
  );
}
