import React, { useEffect, useMemo, useState } from 'react';
import { Button, Input, InputNumber, Popconfirm, Space, Table } from 'antd';
import type { ColumnsType } from 'antd/es/table';

export interface IrrigationRow {
  key: React.Key;
  date: string;
  irrigationAmount: number;
}

export interface IrrigationTableProps {
  value?: IrrigationRow[];
  initialData?: IrrigationRow[];
  onChange?: (rows: IrrigationRow[]) => void;
}

const normalizeRows = (rows?: IrrigationRow[]) => (rows ?? []).map((row, index) => ({
  key: row.key ?? index,
  date: row.date ?? '',
  irrigationAmount: Number(row.irrigationAmount) || 0,
}));

export default function IrrigationTable({ value, initialData, onChange }: IrrigationTableProps) {
  const [rows, setRows] = useState<IrrigationRow[]>(() => normalizeRows(value ?? initialData));
  const [editingKey, setEditingKey] = useState<React.Key | null>(null);
  const [draftRow, setDraftRow] = useState<IrrigationRow | null>(null);

  useEffect(() => {
    if (value !== undefined) {
      setRows(normalizeRows(value));
    }
  }, [value]);

  const commitRows = (nextRows: IrrigationRow[]) => {
    setRows(nextRows);
    onChange?.(nextRows);
  };

  const beginEdit = (row: IrrigationRow) => {
    setEditingKey(row.key);
    setDraftRow({ ...row });
  };

  const cancelEdit = () => {
    setEditingKey(null);
    setDraftRow(null);
  };

  const saveEdit = () => {
    if (!draftRow) {
      return;
    }

    const nextRows = rows.map((row) => (row.key === draftRow.key ? draftRow : row));
    commitRows(nextRows);
    cancelEdit();
  };

  const deleteRow = (key: React.Key) => {
    const nextRows = rows.filter((row) => row.key !== key);
    commitRows(nextRows);

    if (editingKey === key) {
      cancelEdit();
    }
  };

  const columns: ColumnsType<IrrigationRow> = useMemo(() => [
    {
      title: 'Date',
      dataIndex: 'date',
      key: 'date',
      render: (_, record) =>
        editingKey === record.key && draftRow ? (
          <Input
            value={draftRow.date}
            onChange={(event) => setDraftRow({ ...draftRow, date: event.target.value })}
            placeholder="YYYY-MM-DD"
          />
        ) : (
          record.date
        ),
    },
    {
      title: 'Irrigation Amount',
      dataIndex: 'irrigationAmount',
      key: 'irrigationAmount',
      render: (_, record) =>
        editingKey === record.key && draftRow ? (
          <InputNumber
            value={draftRow.irrigationAmount}
            onChange={(value) =>
              setDraftRow({
                ...draftRow,
                irrigationAmount: Number(value) || 0,
              })
            }
            min={0}
            step={0.1}
            style={{ width: '100%' }}
          />
        ) : (
          record.irrigationAmount
        ),
    },
    {
      title: 'Action',
      key: 'action',
      render: (_, record) =>
        editingKey === record.key ? (
          <Space size="small">
            <Button type="primary" onClick={saveEdit}>
              Save
            </Button>
            <Button onClick={cancelEdit}>Cancel</Button>
          </Space>
        ) : (
          <Space size="small">
            <Button onClick={() => beginEdit(record)}>Edit</Button>
            <Popconfirm
              title="Delete this irrigation entry?"
              description="This action cannot be undone."
              onConfirm={() => deleteRow(record.key)}
              okText="Delete"
              cancelText="Cancel"
            >
              <Button danger>Delete</Button>
            </Popconfirm>
          </Space>
        ),
    },
  ], [cancelEdit, deleteRow, draftRow, editingKey, saveEdit]);

  return <Table<IrrigationRow> rowKey="key" columns={columns} dataSource={rows} pagination={false} />;
}