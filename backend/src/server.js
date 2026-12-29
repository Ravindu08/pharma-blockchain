require("dotenv").config();
const app = require("./app");

const PORT = Number(process.env.PORT || 4000);

app.listen(PORT, () => {
  console.log(`[PharmaChain Backend] Listening on http://localhost:${PORT}`);
});
