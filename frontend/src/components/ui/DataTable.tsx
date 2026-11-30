import React from 'react';

export interface ColumnDef<T> {
  key: string;
  header: string;
  align?: 'left' | 'right';
  render: (row: T) => React.ReactNode;
}

interface DataTableProps<T> {
  columns: ColumnDef<T>[];
  data: T[];
  rowKey: (row: T) => string;
  onRowClick?: (row: T) => void;
  emptyMessage?: string;
}

export function DataTable<T>({
  columns,
  data,
  rowKey,
  onRowClick,
  emptyMessage = 'No records found.',
}: DataTableProps<T>) {
  return (
    <div className="bg-white border border-[#DCE3ED] rounded-lg overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-[#F5F7FA] border-b border-[#DCE3ED] text-xs font-semibold text-[#64748B]">
              {columns.map(col => (
                <th
                  key={col.key}
                  className={`py-2.5 px-4 font-semibold whitespace-nowrap ${col.align === 'right' ? 'text-right' : 'text-left'}`}
                >
                  {col.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#DCE3ED] text-sm text-[#172B4D]">
            {data.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="py-10 px-4 text-center text-sm text-[#64748B]">
                  {emptyMessage}
                </td>
              </tr>
            ) : (
              data.map(row => (
                <tr
                  key={rowKey(row)}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  className={`transition-colors ${
                    onRowClick ? 'hover:bg-[#EFF4FF]/60 cursor-pointer' : 'hover:bg-[#F5F7FA]'
                  }`}
                >
                  {columns.map(col => (
                    <td
                      key={col.key}
                      className={`py-3 px-4 align-middle ${col.align === 'right' ? 'text-right' : 'text-left'}`}
                    >
                      {col.render(row)}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
