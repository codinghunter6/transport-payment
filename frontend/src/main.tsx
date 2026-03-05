import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { CssBaseline, ThemeProvider, createTheme } from "@mui/material";
import SearchPage from "./pages/SearchPage";
import BookingPage from "./pages/BookingPage";
import CheckoutPage from "./pages/CheckoutPage";
import ConfirmationPage from "./pages/ConfirmationPage";
import CancelledPage from "./pages/CancelledPage";

const theme = createTheme({
  typography: { fontFamily: "'Inter', sans-serif" },
  palette: {
    primary: { main: "#1a56db" },
    secondary: { main: "#7c3aed" },
    background: { default: "#f4f6f9" },
  },
  shape: { borderRadius: 10 },
  components: {
    MuiButton: {
      styleOverrides: {
        root: { textTransform: "none", fontWeight: 600 },
        containedPrimary: { boxShadow: "none" },
      },
    },
    MuiCard: {
      styleOverrides: { root: { boxShadow: "0 2px 8px rgba(0,0,0,0.07)" } },
    },
  },
});

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<SearchPage />} />
          <Route path="/booking" element={<BookingPage />} />
          <Route path="/booking/checkout" element={<CheckoutPage />} />
          <Route path="/booking/confirmation" element={<ConfirmationPage />} />
          <Route path="/booking/cancelled" element={<CancelledPage />} />
        </Routes>
      </BrowserRouter>
    </ThemeProvider>
  </React.StrictMode>
);
