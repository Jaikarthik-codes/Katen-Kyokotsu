import type { ReactNode } from "react";
import {
  DndContext,
  KeyboardSensor,
  PointerSensor,
  closestCenter,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import {
  SortableContext,
  arrayMove,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { ArrowDown, ArrowUp, GripVertical } from "lucide-react";
import type { Routine } from "../../api/types";
import { RoutineIcon } from "../../components/RoutineIcon";
import { Link } from "react-router-dom";
import styles from "./routines.module.css";

interface RowProps {
  routine: Routine;
  index: number;
  count: number;
  onMove: (from: number, to: number) => void;
  actions: ReactNode;
}

function Row({ routine, index, count, onMove, actions }: RowProps) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id: routine.id });
  return (
    <li
      ref={setNodeRef}
      className={styles.row_item}
      style={{ transform: CSS.Transform.toString(transform), transition, opacity: isDragging ? 0.6 : 1 }}
    >
      <div className={styles.rowMain}>
        <button type="button" className={styles.handle} aria-label={`Drag ${routine.name}`} {...attributes} {...listeners}>
          <GripVertical size={18} aria-hidden="true" />
        </button>
        <RoutineIcon name={routine.icon} />
        <Link to={`/routines/${routine.id}`} className={styles.rowName}>
          {routine.name}
        </Link>
        <button
          type="button"
          className={styles.iconBtn}
          aria-label={`Move up ${routine.name}`}
          disabled={index === 0}
          onClick={() => onMove(index, index - 1)}
        >
          <ArrowUp size={18} aria-hidden="true" />
        </button>
        <button
          type="button"
          className={styles.iconBtn}
          aria-label={`Move down ${routine.name}`}
          disabled={index === count - 1}
          onClick={() => onMove(index, index + 1)}
        >
          <ArrowDown size={18} aria-hidden="true" />
        </button>
      </div>
      {actions}
    </li>
  );
}

interface Props {
  routines: Routine[];
  onReorder: (ids: string[]) => void;
  renderActions: (r: Routine) => ReactNode;
}

export function ReorderList({ routines, onReorder, renderActions }: Props) {
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  const move = (from: number, to: number) => {
    if (to < 0 || to >= routines.length) return;
    onReorder(arrayMove(routines, from, to).map((r) => r.id));
  };

  const onDragEnd = ({ active, over }: DragEndEvent) => {
    if (!over || active.id === over.id) return;
    const from = routines.findIndex((r) => r.id === active.id);
    const to = routines.findIndex((r) => r.id === over.id);
    if (from >= 0 && to >= 0) move(from, to);
  };

  return (
    <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
      <SortableContext items={routines.map((r) => r.id)} strategy={verticalListSortingStrategy}>
        <ul className={styles.list}>
          {routines.map((r, i) => (
            <Row key={r.id} routine={r} index={i} count={routines.length} onMove={move} actions={renderActions(r)} />
          ))}
        </ul>
      </SortableContext>
    </DndContext>
  );
}
