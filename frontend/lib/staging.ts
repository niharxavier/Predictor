import { createPrediction, getPredictionStatus, getPredictionResults, listSimulations } from "./api";

export async function runSimulation(setMessage: (value: string) => void) {
  const query = "A fictional team has two days to test a release and one failing test. Will it ship by Friday?";
  const { simulation_id: id } = await createPrediction({
    query, context_filters: [], simulation_rounds: 1, platform: "reddit",
  });
  if (!id) throw Error();
  const deadline = Date.now() + 90 * 60000;
  while (Date.now() < deadline) {
    const status = await getPredictionStatus(id);
    if (status.simulation_id !== id || status.status === "failed") throw Error();
    if (status.status === "completed") {
      const result = await getPredictionResults(id);
      if (result.status !== "completed" || result.simulation_id !== id ||
          result.query !== query || !result.report || !Object.keys(result.report).length) throw Error();
      const history = await listSimulations();
      if (!history.simulations.some(item => item.simulation_id === id && item.status === "completed")) throw Error();
      setMessage("Prediction completed. Report and saved history verified.");
      return;
    }
    setMessage("Waiting for the worker. Keep this page open.");
    await new Promise(resolve => setTimeout(resolve, 10000));
  }
  throw Error();
}
