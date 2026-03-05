import { AppBar, Box, Container, Toolbar, Typography } from "@mui/material";
import DirectionsBusIcon from "@mui/icons-material/DirectionsBus";
import type { ReactNode } from "react";

interface Props {
  children: ReactNode;
  maxWidth?: "sm" | "md" | "lg";
}

export default function PageLayout({ children, maxWidth = "md" }: Props) {
  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "background.default" }}>
      <AppBar position="static" elevation={0} sx={{ bgcolor: "primary.main" }}>
        <Toolbar>
          <DirectionsBusIcon sx={{ mr: 1.5, fontSize: 28 }} />
          <Typography variant="h6" fontWeight={700} letterSpacing={-0.3}>
            Transport Platform
          </Typography>
        </Toolbar>
      </AppBar>
      <Container maxWidth={maxWidth} sx={{ py: 5 }}>
        {children}
      </Container>
    </Box>
  );
}
