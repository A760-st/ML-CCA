import React from 'react'
import ReactDOM from 'react-dom/client'
import { Streamlit, RenderData } from 'streamlit-component-lib'
import { WarehouseScene, WarehouseData } from './WarehouseScene'

function Root() {
  const [data, setData] = React.useState<WarehouseData | null>(null)
  const [error, setError] = React.useState<string | null>(null)

  React.useEffect(() => {
    const receive = (event: Event) => {
      const render = (event as CustomEvent<RenderData<{ data?: WarehouseData }>>).detail
      const next = render?.args?.data
      if (render?.args && render.args.error) {
        setError(String(render.args.error))
      } else if (!next || !Array.isArray(next.products) || !Array.isArray(next.robots)) {
        setError('The warehouse snapshot is incomplete. The 2D warehouse view remains available below.')
      } else {
        setError(null)
        setData(next)
      }
      requestAnimationFrame(() => Streamlit.setFrameHeight(570))
    }
    Streamlit.events.addEventListener(Streamlit.RENDER_EVENT, receive)
    Streamlit.setComponentReady()
    requestAnimationFrame(() => Streamlit.setFrameHeight(570))
    return () => Streamlit.events.removeEventListener(Streamlit.RENDER_EVENT, receive)
  }, [])

  if (error) return <div style={{fontFamily:'sans-serif',padding:18,color:'#f3c27b'}} role="alert">{error}</div>
  if (!data) return <div style={{fontFamily:'sans-serif',padding:18,color:'#b6cce0'}}>Loading warehouse snapshot…</div>
  return <WarehouseScene data={data} />
}

ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><Root /></React.StrictMode>)

