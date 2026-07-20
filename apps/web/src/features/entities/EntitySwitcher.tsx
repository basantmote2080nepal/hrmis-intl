import { Check, ChevronsUpDown } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '../../components/ui';
import { JURISDICTION_LABEL } from '../../lib/jurisdiction';
import { useEntity } from './EntityProvider';

export function EntitySwitcher() {
  const { entities, activeEntity, setEntityId } = useEntity();
  const navigate = useNavigate();

  if (activeEntity === null) return null;

  const handleSelect = (id: string) => {
    setEntityId(id);
    // Switching the active entity resets to the dashboard (design_README).
    navigate('/');
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        className="inline-flex items-center gap-2 rounded-md border border-border bg-surface px-3 py-1.5 text-sm font-medium text-fg hover:bg-surface-2"
        aria-label="Switch legal entity"
      >
        <span>
          {activeEntity.name}
          <span className="text-muted"> · {JURISDICTION_LABEL[activeEntity.jurisdiction]}</span>
        </span>
        <ChevronsUpDown className="size-4 text-muted" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="min-w-64">
        {entities.map((entity) => (
          <DropdownMenuItem
            key={entity.id}
            onSelect={() => handleSelect(entity.id)}
            className="flex items-center justify-between gap-3"
          >
            <span>
              {entity.name}
              <span className="text-muted"> · {JURISDICTION_LABEL[entity.jurisdiction]}</span>
            </span>
            {entity.id === activeEntity.id ? <Check className="size-4 text-primary" /> : null}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
