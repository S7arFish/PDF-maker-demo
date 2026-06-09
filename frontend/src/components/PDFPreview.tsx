/**
 * PDF 在线预览组件
 * 使用 iframe 嵌入 PDF
 */

import { Card, Button, Space, Typography } from 'antd';
import { DownloadOutlined, CloseOutlined, FullscreenOutlined } from '@ant-design/icons';

const { Text } = Typography;

interface Props {
  pdfUrl: string;
  downloadUrl: string;
  title?: string;
  onClose?: () => void;
}

export default function PDFPreview({ pdfUrl, downloadUrl, title, onClose }: Props) {
  return (
    <Card
      title={
        <Space>
          📄 PDF 预览
          {title && <Text type="secondary">— {title}</Text>}
        </Space>
      }
      extra={
        <Space>
          <Button icon={<DownloadOutlined />} type="primary" href={downloadUrl}>
            下载 PDF
          </Button>
          <Button
            icon={<FullscreenOutlined />}
            href={pdfUrl}
            target="_blank"
          >
            新窗口打开
          </Button>
          {onClose && (
            <Button icon={<CloseOutlined />} onClick={onClose}>
              关闭
            </Button>
          )}
        </Space>
      }
      styles={{ body: { padding: 0, height: 'calc(100vh - 200px)' } }}
    >
      <iframe
        src={pdfUrl}
        title="PDF 预览"
        width="100%"
        height="100%"
        style={{ border: 'none' }}
      />
    </Card>
  );
}
