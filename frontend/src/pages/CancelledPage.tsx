import { Box, Button, Typography } from "@mui/material";
import CancelOutlinedIcon from "@mui/icons-material/CancelOutlined";
import { useNavigate } from "react-router-dom";
import PageLayout from "../components/PageLayout";

export default function CancelledPage() {
  const navigate = useNavigate();
  return (
    <PageLayout maxWidth="sm">
      <Box textAlign="center" py={6}>
        <CancelOutlinedIcon sx={{ fontSize: 72, color: "warning.main", mb: 2 }} />
        <Typography variant="h4" fontWeight={700} gutterBottom>
          Payment Cancelled
        </Typography>
        <Typography color="text.secondary" mb={4}>
          You cancelled the payment. Your seat reservation has been released.
          No charge was made to your card.
        </Typography>
        <Button variant="contained" size="large" onClick={() => navigate("/")}>
          Search Trips Again
        </Button>
      </Box>
    </PageLayout>
  );
}
