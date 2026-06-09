/**
 * 设置弹窗 — 基础设置（选择 LLM 提供商 + API Key）+ 高级设置（模型参数）
 */

import { useState, useEffect } from 'react';
import {
  Modal,
  Tabs,
  Form,
  Input,
  InputNumber,
  Select,
  Button,
  Space,
  Tag,
  Typography,
  Spin,
  message,
  Divider,
} from 'antd';
import {
  SettingOutlined,
  KeyOutlined,
  ToolOutlined,
  CheckCircleFilled,
  CloseCircleFilled,
  CloudOutlined,
  DesktopOutlined,
} from '@ant-design/icons';
import { getConfig, updateConfig } from '../services/api';
import type { AppConfig, AppConfigUpdate, LLMProvider } from '../types';

const { Text } = Typography;

interface Props {
  open: boolean;
  onClose: () => void;
}

/** 提供商配置 */
const PROVIDERS: Record<LLMProvider, {
  name: string;
  icon: React.ReactNode;
  keyField: string;
  keyPlaceholder: string;
  defaultModel: string;
  needsKey: boolean;
  isCustom?: boolean;
}> = {
  anthropic: {
    name: 'Anthropic (Claude)',
    icon: '🤖',
    keyField: 'anthropic_api_key',
    keyPlaceholder: 'sk-ant-api03-...',
    defaultModel: 'claude-sonnet-4-20250514',
    needsKey: true,
  },
  openai: {
    name: 'OpenAI (GPT)',
    icon: '🟢',
    keyField: 'openai_api_key',
    keyPlaceholder: 'sk-proj-...',
    defaultModel: 'gpt-4o',
    needsKey: true,
  },
  deepseek: {
    name: 'DeepSeek',
    icon: '🔵',
    keyField: 'deepseek_api_key',
    keyPlaceholder: 'sk-...',
    defaultModel: 'deepseek-chat',
    needsKey: true,
  },
  ollama: {
    name: 'Ollama (本地模型)',
    icon: '🦙',
    keyField: '',
    keyPlaceholder: '',
    defaultModel: 'qwen2.5:14b',
    needsKey: false,
  },
  google: {
    name: 'Google (Gemini)',
    icon: '🔴',
    keyField: 'google_api_key',
    keyPlaceholder: 'AIza...',
    defaultModel: 'gemini-2.0-flash',
    needsKey: true,
  },
  mimo: {
    name: '小米 (MiMo)',
    icon: '🟠',
    keyField: 'mimo_api_key',
    keyPlaceholder: 'sk-...',
    defaultModel: 'mimo-v2.5-pro',
    needsKey: true,
  },
  custom: {
    name: '自定义提供商',
    icon: '⚙️',
    keyField: 'custom_api_key',
    keyPlaceholder: 'sk-...',
    defaultModel: '',
    needsKey: true,
    isCustom: true,
  },
};

function isConfigured(val: string): boolean {
  return !!val && val !== '';
}

export default function SettingsModal({ open, onClose }: Props) {
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [selectedProvider, setSelectedProvider] = useState<LLMProvider>('anthropic');
  const [basicForm] = Form.useForm();
  const [advancedForm] = Form.useForm();

  // 打开时加载配置
  useEffect(() => {
    if (!open) return;
    setLoading(true);
    getConfig()
      .then((data) => {
        setConfig(data);
        setSelectedProvider(data.llm_provider);
        basicForm.resetFields();
        // 自定义提供商：回填 base_url 和名称（不回填 key）
        if (data.llm_provider === 'custom') {
          basicForm.setFieldsValue({
            custom_base_url: data.custom_base_url || '',
            custom_provider_name: data.custom_provider_name || '',
          });
        }
        advancedForm.setFieldsValue({
          llm_model: data.llm_model,
          llm_temperature: data.llm_temperature,
          llm_max_tokens: data.llm_max_tokens,
        });
      })
      .catch(() => message.error('加载配置失败'))
      .finally(() => setLoading(false));
  }, [open]);

  const handleProviderChange = (provider: LLMProvider) => {
    setSelectedProvider(provider);
    basicForm.setFieldsValue({
      api_key: '',
      custom_provider_name: provider === 'custom' ? (config?.custom_provider_name || '') : '',
      custom_base_url: provider === 'custom' ? (config?.custom_base_url || '') : '',
    });
  };

  const handleSaveBasic = async () => {
    try {
      const values = await basicForm.validateFields();
      setSaving(true);

      const provider = selectedProvider;
      const providerConfig = PROVIDERS[provider];
      const updates: AppConfigUpdate = {};

      // 切换 provider
      if (provider !== config?.llm_provider) {
        updates.llm_provider = provider;
        // 如果切换了 provider，自动设置默认模型（自定义提供商不覆盖）
        if (providerConfig.defaultModel) {
          updates.llm_model = providerConfig.defaultModel;
        }
      }

      // 保存 API Key（如果有填）
      if (providerConfig.needsKey && values.api_key?.trim()) {
        updates[providerConfig.keyField as keyof AppConfigUpdate] = values.api_key.trim();
      }

      // 自定义提供商的额外字段
      if (provider === 'custom') {
        if (values.custom_provider_name !== undefined) {
          updates.custom_provider_name = values.custom_provider_name?.trim() || '';
        }
        if (!values.custom_base_url?.trim()) {
          message.error('自定义提供商必须填写 API Base URL');
          return;
        }
        updates.custom_base_url = values.custom_base_url.trim();
      }

      // 保存其他可选 key
      if (values.tavily_api_key?.trim()) {
        updates.tavily_api_key = values.tavily_api_key.trim();
      }
      if (values.mathpix_app_id?.trim()) {
        updates.mathpix_app_id = values.mathpix_app_id.trim();
      }
      if (values.mathpix_app_key?.trim()) {
        updates.mathpix_app_key = values.mathpix_app_key.trim();
      }

      if (Object.keys(updates).length === 0) {
        message.info('没有需要保存的更改');
        return;
      }

      const result = await updateConfig(updates);
      setConfig(result);
      basicForm.setFieldsValue({
        api_key: '',
        tavily_api_key: '',
        mathpix_app_id: '',
        mathpix_app_key: '',
      });
      message.success('设置已保存');
    } catch {
      // validation error
    } finally {
      setSaving(false);
    }
  };

  const handleSaveAdvanced = async () => {
    try {
      const values = await advancedForm.validateFields();
      setSaving(true);

      const updates: AppConfigUpdate = {};
      if (values.llm_model !== config?.llm_model) updates.llm_model = values.llm_model;
      if (values.llm_temperature !== config?.llm_temperature) updates.llm_temperature = values.llm_temperature;
      if (values.llm_max_tokens !== config?.llm_max_tokens) updates.llm_max_tokens = values.llm_max_tokens;

      if (Object.keys(updates).length === 0) {
        message.info('没有需要保存的更改');
        return;
      }

      const result = await updateConfig(updates);
      setConfig(result);
      message.success('高级设置已保存');
    } catch {
      // validation error
    } finally {
      setSaving(false);
    }
  };

  const statusIcon = (configured: boolean) =>
    configured ? (
      <CheckCircleFilled style={{ color: '#52c41a' }} />
    ) : (
      <CloseCircleFilled style={{ color: '#ff4d4f' }} />
    );

  const providerConfig = PROVIDERS[selectedProvider];

  const basicTab = (
    <Spin spinning={loading}>
      <Form form={basicForm} layout="vertical" style={{ marginTop: 16 }}>
        {/* LLM 提供商选择 */}
        <Form.Item label={<Space><CloudOutlined /> AI 模型提供商</Space>}>
          <Select
            value={selectedProvider}
            onChange={handleProviderChange}
            style={{ width: '100%' }}
            options={Object.entries(PROVIDERS).map(([key, p]) => ({
              value: key,
              label: (
                <Space>
                  <span>{p.icon}</span>
                  <span>
                    {key === 'custom' && config?.custom_provider_name
                      ? config.custom_provider_name
                      : p.name}
                  </span>
                  {key === 'ollama' && <Tag color="green">免费</Tag>}
                  {key === 'custom' && <Tag color="purple">自定义</Tag>}
                </Space>
              ),
            }))}
          />
        </Form.Item>

        {/* 自定义提供商的额外配置字段 */}
        {selectedProvider === 'custom' && (
          <>
            <Form.Item
              label="提供商显示名称"
              name="custom_provider_name"
              extra="可选，用于在界面上显示（如：我的中转站）"
            >
              <Input placeholder="自定义提供商" autoComplete="off" />
            </Form.Item>
            <Form.Item
              label={
                <Space>
                  <span>API Base URL</span>
                  {config && config.custom_base_url && (
                    <Text type="secondary" style={{ fontSize: 12 }}>
                      当前: {config.custom_base_url}
                    </Text>
                  )}
                </Space>
              }
              name="custom_base_url"
              extra="兼容 OpenAI 格式的接口地址，末尾加 /v1，如 https://api.example.com/v1"
            >
              <Input placeholder="https://api.example.com/v1" autoComplete="off" />
            </Form.Item>
          </>
        )}

        {/* 当前 provider 的 API Key */}
        {providerConfig.needsKey && (
          <Form.Item
            label={
              <Space>
                <span>
                  {selectedProvider === 'custom' ? '自定义 API Key' : `${providerConfig.name} API Key`}
                </span>
                {config && selectedProvider !== 'custom' && statusIcon(isConfigured(
                  config[providerConfig.keyField as keyof AppConfig] as string
                ))}
                {selectedProvider === 'custom' && config && statusIcon(isConfigured(config.custom_api_key))}
                {selectedProvider !== 'custom' && config?.[providerConfig.keyField as keyof AppConfig] && (
                  <Text type="secondary" style={{ fontSize: 12 }}>
                    当前: {config[providerConfig.keyField as keyof AppConfig] as string}
                  </Text>
                )}
                {selectedProvider === 'custom' && config?.custom_api_key && (
                  <Text type="secondary" style={{ fontSize: 12 }}>
                    当前: {config.custom_api_key}
                  </Text>
                )}
              </Space>
            }
            name="api_key"
            extra={selectedProvider === 'custom' ? '部分中转站不需要 Key，可留空' : '留空则不修改'}
          >
            <Input.Password
              prefix={<KeyOutlined />}
              placeholder={selectedProvider === 'custom' ? 'sk-... （可留空）' : providerConfig.keyPlaceholder}
              autoComplete="off"
            />
          </Form.Item>
        )}

        {!providerConfig.needsKey && (
          <div style={{ marginBottom: 16, padding: '8px 12px', background: '#f6ffed', border: '1px solid #b7eb8f', borderRadius: 6 }}>
            <Space>
              <DesktopOutlined style={{ color: '#52c41a' }} />
              <Text>Ollama 在本地运行，无需 API Key。请确保 Ollama 已启动并已下载模型。</Text>
            </Space>
          </div>
        )}

        <Divider style={{ margin: '16px 0' }} />

        {/* 可选：其他服务的 Key */}
        <Form.Item
          label={
            <Space>
              <span>Tavily API Key</span>
              <Tag>可选 — 联网搜题</Tag>
              {config && statusIcon(isConfigured(config.tavily_api_key))}
            </Space>
          }
          name="tavily_api_key"
          extra="联网搜索真题功能，不填则只能用本地题库"
        >
          <Input.Password prefix={<KeyOutlined />} placeholder="tvly-..." autoComplete="off" />
        </Form.Item>

        <Form.Item
          label={
            <Space>
              <span>Mathpix App ID</span>
              <Tag>可选 — OCR 识别</Tag>
              {config && statusIcon(isConfigured(config.mathpix_app_id))}
            </Space>
          }
          name="mathpix_app_id"
        >
          <Input prefix={<KeyOutlined />} placeholder="Mathpix App ID" autoComplete="off" />
        </Form.Item>

        <Form.Item
          label={
            <Space>
              <span>Mathpix App Key</span>
              <Tag>可选 — OCR 识别</Tag>
              {config && statusIcon(isConfigured(config.mathpix_app_key))}
            </Space>
          }
          name="mathpix_app_key"
        >
          <Input.Password prefix={<KeyOutlined />} placeholder="Mathpix App Key" autoComplete="off" />
        </Form.Item>

        <Form.Item>
          <Button type="primary" onClick={handleSaveBasic} loading={saving} block>
            保存设置
          </Button>
        </Form.Item>
      </Form>
    </Spin>
  );

  const advancedTab = (
    <Spin spinning={loading}>
      <Form form={advancedForm} layout="vertical" style={{ marginTop: 16 }}>
        <Form.Item
          label="模型名称"
          name="llm_model"
          extra={
            <>
              {selectedProvider === 'custom'
                ? <Text type="secondary">填写中转站支持的模型名称，如 gpt-4o、claude-3-5-sonnet 等</Text>
                : <>当前提供商默认: <Text code>{providerConfig.defaultModel}</Text></>
              }
              {selectedProvider === 'ollama' && (
                <><br /><Text type="secondary">需要先用 ollama pull 下载模型</Text></>
              )}
            </>
          }
        >
          <Input placeholder={providerConfig.defaultModel} />
        </Form.Item>

        <Form.Item
          label="温度 (Temperature)"
          name="llm_temperature"
          extra="0 = 确定性最高，1 = 最有创意，推荐 0.3"
        >
          <InputNumber min={0} max={1} step={0.1} style={{ width: '100%' }} />
        </Form.Item>

        <Form.Item
          label="最大 Token 数"
          name="llm_max_tokens"
          extra="单次 LLM 调用的最大输出长度"
        >
          <InputNumber min={256} max={16384} step={256} style={{ width: '100%' }} />
        </Form.Item>

        <Form.Item>
          <Button type="primary" onClick={handleSaveAdvanced} loading={saving} block>
            保存高级设置
          </Button>
        </Form.Item>
      </Form>
    </Spin>
  );

  return (
    <Modal
      title={
        <Space>
          <SettingOutlined />
          <span>系统设置</span>
        </Space>
      }
      open={open}
      onCancel={onClose}
      footer={null}
      width={560}
      destroyOnClose
    >
      <Tabs
        defaultActiveKey="basic"
        items={[
          {
            key: 'basic',
            label: (
              <Space>
                <KeyOutlined />
                <span>AI 模型 & API Key</span>
              </Space>
            ),
            children: basicTab,
          },
          {
            key: 'advanced',
            label: (
              <Space>
                <ToolOutlined />
                <span>高级设置</span>
              </Space>
            ),
            children: advancedTab,
          },
        ]}
      />
    </Modal>
  );
}
