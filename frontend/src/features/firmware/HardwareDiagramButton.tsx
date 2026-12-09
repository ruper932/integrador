import { FileDown } from 'lucide-react'

import { Button } from '@/components/ui/button'

// PDF estático generado por docs/hardware/generar_diagrama_hardware.py (se sirve con el frontend, sin Internet).
const HREF = `${import.meta.env.BASE_URL}documentos/diagrama_hardware_estacion.pdf`

/** Descarga el diagramado del hardware de la estación (ESP32 de 30 y 38 pines, sensores y materiales). */
export function HardwareDiagramButton() {
  return (
    <Button variant="outline" asChild>
      <a href={HREF} download="diagrama_hardware_estacion.pdf">
        <FileDown /> Diagrama de hardware (PDF)
      </a>
    </Button>
  )
}
